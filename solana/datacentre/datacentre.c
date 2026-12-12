// Three-party project escrow for the Hertfordshire data centre demo.
// Byte arrays keep the wire format stable and avoid unaligned integer loads.
#include <sol/cpi.h>
#include <sol/deserialize.h>
#include <sol/string.h>

enum Error {
    MALFORMED = 1, ACCOUNT, UNAUTHORISED, STATE, TERMS,
    QUOTE_TOTAL, CAP, MINIMUM, REQUIREMENTS, ATTESTATION
};
enum Phase { EMPTY, OPEN, FUNDED, RELEASED };
enum Requirement { GRID = 1, RESERVATION = 2 };
static const uint64_t UNIT = 1000000; // Test lamports per simulated funding unit.
static const SolPubkey SYSTEM = {{0}};

typedef struct {
    SolPubkey investors[3];
    SolPubkey contractor;
    SolPubkey harness;
    uint8_t platform;
    uint8_t measurement[48];
} Mandate;

typedef struct {
    uint8_t cap[2];
    uint8_t minimum_other[2];
    uint8_t required;
} Pledge;

typedef struct {
    uint8_t total[2];
    uint8_t flags;
    uint8_t shares[3][2];
    uint8_t grid_mw[2];
    uint8_t grid_date[4];
    uint8_t reserved_mw[2];
    uint8_t years[2];
} Deal;

typedef struct {
    uint8_t phase;
    Mandate mandate;
    Pledge pledges[3];
    Deal deal;
    SolPubkey grid;
    SolPubkey space;
    uint8_t reserved[12];
} Project;

static_assert(sizeof(Project) == 320, "Project account layout");
static_assert(sizeof(Mandate) == 209, "Mandate wire layout");
static_assert(sizeof(Deal) == 19, "Deal wire layout");

static uint16_t read16(const uint8_t *data) {
    return data[0] | ((uint16_t)data[1] << 8);
}

static uint32_t read32(const uint8_t *data) {
    return read16(data) | ((uint32_t)read16(data + 2) << 16);
}

static uint64_t read64(const uint8_t *data) {
    return read32(data) | ((uint64_t)read32(data + 4) << 32);
}

static bool signs(const SolAccountInfo *account, const SolPubkey *key) {
    return account->is_signer && SolPubkey_same(account->key, key);
}

static bool valid_pin(const Mandate *mandate) {
    bool nonzero = false;
    for (int i = 0; i < 48; i++) {
        if (mandate->measurement[i]) nonzero = true;
    }
    uint8_t platform = mandate->platform;
    if (platform == 0) return !nonzero;
    return nonzero && (platform == 1 || platform == 2 || platform == 3 || platform == 5);
}

static uint64_t initialise(const SolParameters *params, Project *project) {
    if (params->ka_num != 1 || params->data_len != 274) return MALFORMED;
    if (!params->ka[0].is_signer) return UNAUTHORISED;
    if (project->phase != EMPTY) return STATE;
    sol_memcpy(&project->mandate, params->data + 1, sizeof(Mandate));
    sol_memcpy(&project->grid, params->data + 210, 32);
    sol_memcpy(&project->space, params->data + 242, 32);
    const Mandate *m = &project->mandate;
    if (!valid_pin(m)) return ATTESTATION;
    const SolPubkey *keys[] = {
        &m->investors[0], &m->investors[1], &m->investors[2], &m->contractor,
        &m->harness, &project->grid, &project->space, params->ka[0].key, &SYSTEM
    };
    for (int i = 0; i < 8; i++) {
        for (int j = i + 1; j < 9; j++) {
            if (SolPubkey_same(keys[i], keys[j])) return ACCOUNT;
        }
    }
    project->phase = OPEN;
    return SUCCESS;
}

static uint64_t deposit(SolAccountInfo *accounts, uint64_t amount) {
    if (!SolPubkey_same(accounts[2].key, &SYSTEM) || !accounts[2].executable) return ACCOUNT;
    // SystemInstruction::Transfer (u32 variant followed by u64 lamports).
    uint8_t transfer[12] = {2};
    sol_memcpy(transfer + 4, &amount, sizeof(amount));
    SolAccountMeta metas[] = {{accounts[1].key, true, true}, {accounts[0].key, true, false}};
    SolInstruction ix = {accounts[2].key, metas, 2, transfer, sizeof(transfer)};
    return sol_invoke(&ix, accounts, 3);
}

static uint64_t pay(SolAccountInfo *escrow, SolAccountInfo *destination, uint16_t units) {
    uint64_t amount = units * UNIT;
    if (!destination->is_writable || *escrow->lamports < amount ||
        *destination->lamports > UINT64_MAX - amount) return ACCOUNT;
    *escrow->lamports -= amount;
    *destination->lamports += amount;
    return SUCCESS;
}

static uint64_t pledge(const SolParameters *params, Project *project, bool withdraw) {
    if (params->ka_num != (withdraw ? 2 : 3) || params->data_len != (withdraw ? 2 : 7))
        return MALFORMED;
    if (project->phase != OPEN) return STATE;
    uint8_t seat = params->data[1];
    SolAccountInfo *accounts = params->ka;
    if (seat >= 3 || !signs(&accounts[1], &project->mandate.investors[seat]))
        return UNAUTHORISED;
    if (!accounts[1].is_writable) return ACCOUNT;
    Pledge *current = &project->pledges[seat];
    uint16_t cap = read16(current->cap);
    if (withdraw) {
        if (!cap) return STATE;
        sol_memset(current, 0, sizeof(Pledge));
        return pay(&accounts[0], &accounts[1], cap);
    }
    if (cap) return STATE;
    const Pledge *offer = (const Pledge *)(params->data + 2);
    if (!read16(offer->cap) || offer->required > (GRID | RESERVATION)) return TERMS;
    uint64_t error = deposit(accounts, read16(offer->cap) * UNIT);
    if (error) return error;
    sol_memcpy(current, offer, sizeof(Pledge));
    return SUCCESS;
}

static bool valid_date(uint32_t yyyymmdd) {
    static const uint8_t days[] = {31,28,31,30,31,30,31,31,30,31,30,31};
    uint32_t year = yyyymmdd / 10000;
    uint32_t month = yyyymmdd / 100 % 100;
    uint32_t day = yyyymmdd % 100;
    if (year < 1000 || year > 9999 || month < 1 || month > 12 || day == 0) return false;
    bool leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    return day <= days[month - 1] + (month == 2 && leap);
}

static uint64_t check_deal(const Project *project, const Deal *deal) {
    uint32_t date = read32(deal->grid_date);
    if (!valid_date(date) || read16(deal->reserved_mw) > read16(deal->grid_mw))
        return REQUIREMENTS;
    uint8_t flags = 0;
    if (read16(deal->grid_mw) >= 30 && date <= 20290630) flags |= GRID;
    if (read16(deal->reserved_mw) >= 6 && read16(deal->years) >= 10) flags |= RESERVATION;
    if (flags != deal->flags) return REQUIREMENTS;
    uint32_t sum = 0;
    for (int i = 0; i < 3; i++) {
        const Pledge *p = &project->pledges[i];
        uint16_t share = read16(deal->shares[i]);
        if (!read16(p->cap)) return STATE;
        if (!share || share > read16(p->cap)) return CAP;
        if ((flags & p->required) != p->required) return REQUIREMENTS;
        sum += share;
    }
    if (sum != read16(deal->total)) return QUOTE_TOTAL;
    for (int i = 0; i < 3; i++) {
        uint16_t minimum = read16(project->pledges[i].minimum_other);
        for (int j = 0; j < 3; j++) {
            if (i != j && read16(deal->shares[j]) < minimum) return MINIMUM;
        }
    }
    return SUCCESS;
}

// Solana Confidential Compute, Mode A V2, devnet verifier and canonical Clock.
static bool attested(const Mandate *m, const SolAccountInfo *record,
                     const SolAccountInfo *clock) {
    static const SolPubkey verifier = {{
        0x03,0x69,0xa6,0x41,0x3d,0xa2,0x96,0xae,0x55,0xd0,0x01,0x86,0x28,0x60,0x6a,0x2f,
        0x2d,0xb7,0x7d,0xdd,0x4d,0x9d,0x45,0xeb,0x35,0x4d,0x18,0x7b,0x37,0x98,0xda,0x08
    }};
    static const SolPubkey clock_key = {{
        0x06,0xa7,0xd5,0x17,0x18,0xc7,0x74,0xc9,0x28,0x56,0x63,0x98,0x69,0x1d,0x5e,0xb6,
        0x8b,0x5e,0xb8,0xa3,0x9b,0x4b,0x6d,0x5c,0x73,0x55,0x5b,0x21,0,0,0,0
    }};
    static const SolPubkey sysvar = {{
        0x06,0xa7,0xd5,0x17,0x18,0x75,0xf7,0x29,0xc7,0x3d,0x93,0x40,0x8f,0x21,0x61,0x20,
        0x06,0x7e,0xd8,0x8c,0x76,0xe0,0x8c,0x28,0x7f,0xc1,0x94,0x60,0,0,0,0
    }};
    static const uint8_t tag[8] = {43,255,114,40,233,28,127,238};
    static const uint8_t seed[] = "attested_signer_v2";
    if (clock->data_len != 40 || !SolPubkey_same(clock->key, &clock_key) ||
        !SolPubkey_same(clock->owner, &sysvar) || clock->executable) return false;
    if (record->data_len != 154 || record->executable || !SolPubkey_same(record->owner, &verifier))
        return false;
    const SolSignerSeed seeds[] = {{seed, sizeof(seed) - 1}, {m->harness.x, 32}};
    SolPubkey expected;
    uint8_t bump;
    if (sol_try_find_program_address(seeds, 2, &verifier, &expected, &bump) ||
        !SolPubkey_same(record->key, &expected)) return false;
    const uint8_t *data = record->data;
    if (data[145] != bump || sol_memcmp(data, tag, sizeof(tag)) ||
        sol_memcmp(data + 8, m->harness.x, 32) || data[40] != m->platform ||
        sol_memcmp(data + 41, m->measurement, 48)) return false;
    uint64_t slot = read64(clock->data);
    uint64_t expiry = read64(data + 137);
    int64_t now = (int64_t)read64(clock->data + 32);
    return expiry != 0 && read64(data + 129) <= slot && slot <= expiry &&
           now >= 0 && now < (int64_t)read64(data + 146);
}

static uint64_t fund(const SolParameters *params, Project *project) {
    if (project->phase != OPEN) return STATE;
    const Mandate *m = &project->mandate;
    if (params->data_len != 20 || params->ka_num < 8) return MALFORMED;
    SolAccountInfo *accounts = params->ka;
    if (!signs(&accounts[1], &m->contractor) || !signs(&accounts[2], &m->harness) ||
        !signs(&accounts[6], &project->grid) || !signs(&accounts[7], &project->space))
        return UNAUTHORISED;
    if (m->platform) {
        if (params->ka_num != 10 || !attested(m, &accounts[8], &accounts[9])) return ATTESTATION;
    } else if (params->ka_num != 8) return MALFORMED;
    const Deal *deal = (const Deal *)(params->data + 1);
    uint64_t error = check_deal(project, deal);
    if (error) return error;
    for (int i = 0; i < 3; i++) {
        SolAccountInfo *investor = &accounts[3 + i];
        if (!SolPubkey_same(investor->key, &m->investors[i])) return ACCOUNT;
        uint16_t refund = read16(project->pledges[i].cap) - read16(deal->shares[i]);
        error = pay(&accounts[0], investor, refund);
        if (error) return error;
    }
    sol_memcpy(&project->deal, deal, sizeof(Deal));
    project->phase = FUNDED;
    return SUCCESS;
}

static uint64_t release(const SolParameters *params, Project *project) {
    if (params->ka_num != 5 || params->data_len != 1) return MALFORMED;
    if (project->phase != FUNDED) return STATE;
    SolAccountInfo *accounts = params->ka;
    if (!SolPubkey_same(accounts[1].key, &project->mandate.contractor)) return ACCOUNT;
    for (int i = 0; i < 3; i++) {
        if (!signs(&accounts[2 + i], &project->mandate.investors[i])) return UNAUTHORISED;
    }
    project->phase = RELEASED;
    return pay(&accounts[0], &accounts[1], read16(project->deal.total));
}

uint64_t entrypoint(const uint8_t *input) {
    SolAccountInfo accounts[10];
    SolParameters params = {.ka = accounts};
    if (*(const uint64_t *)input > SOL_ARRAY_SIZE(accounts) ||
        !sol_deserialize(input, &params, SOL_ARRAY_SIZE(accounts)) ||
        !params.ka_num || !params.data_len) return MALFORMED;
    if (!accounts[0].is_writable || accounts[0].executable ||
        accounts[0].data_len != sizeof(Project) ||
        !SolPubkey_same(accounts[0].owner, params.program_id)) return ACCOUNT;
    Project *project = (Project *)accounts[0].data;
    switch (params.data[0]) {
        case 0: return initialise(&params, project);
        case 1: return pledge(&params, project, false);
        case 2: return fund(&params, project);
        case 3: return pledge(&params, project, true);
        case 4: return release(&params, project);
        default: return MALFORMED;
    }
}
