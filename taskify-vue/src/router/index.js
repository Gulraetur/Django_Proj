import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  { path: '/login', component: () => import('@/views/LoginView.vue') },
  { path: '/register', component: () => import('@/views/RegisterView.vue') },
  { path: '/', component: () => import('@/views/HomeView.vue') },
  { path: '/catalog', component: () => import('@/views/CatalogView.vue') },
  { path: '/tasks/create', component: () => import('@/views/TaskCreateView.vue') },
  { path: '/tasks/:id', component: () => import('@/views/TaskDetailView.vue') },
  { path: '/tasks/:id/edit', component: () => import('@/views/TaskEditView.vue') },
  { path: '/users/:id', component: () => import('@/views/UserProfileView.vue') },
  { path: '/profile', component: () => import('@/views/ProfileView.vue') },
  { path: '/feedback', component: () => import('@/views/FeedbackView.vue') },
  { path: '/moderation', component: () => import('@/views/ModerationView.vue'), meta: { moderatorOnly: true } },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.path !== '/login' && to.path !== '/register' && !auth.isAuthenticated) return '/login'
  if (auth.isAuthenticated && !auth.user) await auth.fetchUser()
  if (to.meta.moderatorOnly && auth.user?.role !== 'moderator') return '/'
  return true
})

export default router
