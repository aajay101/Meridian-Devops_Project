import { config, enableAutoUnmount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/api/axios', () => ({ default: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } }))
vi.mock('vue-router', () => {
  const router = { push: vi.fn() }
  return { useRouter: () => router, useRoute: () => ({ params: { id: '1' }, query: {} }),
    onBeforeRouteLeave: vi.fn() }
})

enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers({ toFake: ['setTimeout','clearTimeout','setInterval','clearInterval','performance','Date'] })
  sessionStorage.clear()
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore().user = { user_id: 7 }
  config.global.plugins = [pinia]
  config.global.stubs = { RouterLink: true, ExportButton: true }
  config.global.provide = { toast: { success: vi.fn(), error: vi.fn(), warning: vi.fn() } }
  Element.prototype.scrollIntoView = vi.fn()
})
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  document.body.replaceChildren()
})
