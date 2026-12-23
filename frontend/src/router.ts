import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouterHistory } from 'vue-router'
import { APP, HOME } from './app.config'
import DiscoverPage from './pages/DiscoverPage.vue'
import OverviewPage from './pages/OverviewPage.vue'
import ServicePage from './pages/ServicePage.vue'
import { lastService } from './services/last-service'

// Hash addresses need no server rules and work below any proxy path.
export function createAppRouter(history: RouterHistory = createWebHashHistory()) {
  const router = createRouter({
    history,
    routes: [
      // The hub opens where the user left it.
      { path: '/', redirect: () => { const id = lastService(); return id ? `/services/${id}` : HOME } },
      { path: '/overview', component: OverviewPage, meta: { title: 'Overview' } },
      { path: '/discover', component: DiscoverPage, meta: { title: 'Discover' } },
      { path: '/services/:id', component: ServicePage, meta: { title: 'Services' } },
      { path: '/:pathMatch(.*)*', redirect: HOME },
    ],
  })
  router.afterEach((to) => {
    document.title = `${to.meta.title} · ${APP.name}`
  })
  return router
}
