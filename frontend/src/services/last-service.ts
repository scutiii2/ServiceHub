import { APP } from '../app.config'

const KEY = `${APP.key}.sel`

/** The service that opens when the hub opens. */
export const lastService = () => localStorage.getItem(KEY)
export const keepLastService = (id: string) => localStorage.setItem(KEY, id)
export const dropLastService = () => localStorage.removeItem(KEY)
