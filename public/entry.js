// Existing shared Agent Spotcheck links use these settings at the site root.
const params = new URLSearchParams(location.search)
const legacy = ['agent', 'mode', 'template'].some(name => params.has(name))
const page = legacy ? './spotcheck.html' : './datacentre.html'
location.replace(page + location.search + location.hash)
