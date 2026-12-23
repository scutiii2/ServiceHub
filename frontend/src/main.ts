import { createApp } from 'vue'
import '@fontsource-variable/inter'
import './styles/index.css'
import { apiKey } from './api/api'
import { hubApi } from './api/hub'
import App from './App.vue'
import SetupPage from './pages/SetupPage.vue'
import { createAppRouter } from './router'
import { trackPlaceholders } from './ui/placeholders'
import { trackPressFocus } from './ui/press-focus'
import { trackTheme } from './ui/theme'

trackTheme()
trackPressFocus()
trackPlaceholders()

// The server gives /setup its own headers, so it is an address of its own and not a route.
const setup = /\/setup\/?$/.test(location.pathname)
const app = createApp(setup ? SetupPage : App).provide(apiKey, hubApi())
if (setup) document.title = 'Set up ServiceHub'
else app.use(createAppRouter())
app.mount('#app')
document.documentElement.classList.remove('hydrating')
