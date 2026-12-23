/** Everything that names the app. `key` prefixes what it saves in the browser. */
export const APP = { name: 'ServiceHub', key: 'hub' }

export const HOME = '/overview'

/** Sidebar on wide screens, bottom bar on phones. Icons are the `i-<name>` symbols in index.html. */
export const NAV = [
  { to: '/overview', label: 'Overview', icon: 'dashboard' },
  { to: '/discover', label: 'Discover', icon: 'search' },
]
