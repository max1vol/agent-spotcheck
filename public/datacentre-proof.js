// Captures exported by this demo are legacy Solana transactions with fewer
// than 128 signing keys and accounts. Verify the actual transaction messages.
export async function checkArchivedSignatures(bundle) {
  if (bundle.version !== 1 || bundle.network !== 'local' || bundle.transactions.length < 5) {
    throw new Error('Unsupported recorded run.')
  }
  for (const event of bundle.transactions) {
    const signed = Uint8Array.from(atob(event.transaction), char => char.charCodeAt(0))
    const count = signed[0]
    const message = signed.slice(1 + count * 64)
    if (!count || count >= 128 || message[0] !== count || message[3] >= 128 ||
        message[3] < count || message.length <= 4 + message[3] * 32 + 32) {
      throw new Error('Invalid Solana message.')
    }
    for (let index = 0; index < count; index++) {
      const key = await crypto.subtle.importKey('raw', message.slice(4 + index * 32, 36 + index * 32),
        {name: 'Ed25519'}, false, ['verify'])
      const signature = signed.slice(1 + index * 64, 65 + index * 64)
      if (!await crypto.subtle.verify('Ed25519', key, signature, message)) {
        throw new Error('A recorded Solana signature is invalid.')
      }
    }
  }
  return bundle.transactions.length
}
