import type { Api } from './api'

/** What `useData` can load. Pages that name the same data share it. */
export const QUERIES = {
  services: (api: Api) => api.listServices(),
  found: (api: Api) => api.discover(),
  config: (api: Api) => api.getConfig(),
}
