<template>
  <div class="container mt-4">
    <div v-if="loading" class="text-muted py-5 text-center">Загрузка профиля…</div>
    <div v-else-if="error" class="alert alert-danger">{{ error }}</div>

    <template v-else-if="profile">
      <div class="card mb-4">
        <div class="card-body d-flex flex-wrap align-items-center gap-4">
          <img
            v-if="profile.avatar"
            :src="profile.avatar"
            class="rounded-circle avatar"
            alt="Аватар"
          />
          <div v-else class="rounded-circle avatar avatar-placeholder">{{ initials }}</div>

          <div class="flex-grow-1">
            <h2 class="mb-1">{{ profile.full_name }}</h2>
            <div class="text-muted">@{{ profile.username }}</div>
            <div class="mt-2">
              <span v-if="profile.is_customer" class="badge bg-primary me-1">Заказчик</span>
              <span v-if="profile.is_executor" class="badge bg-success me-1">Исполнитель</span>
              <span v-if="!profile.is_customer && !profile.is_executor" class="badge bg-secondary">Пользователь</span>
            </div>
          </div>

          <router-link v-if="isSelf" to="/profile" class="btn btn-outline-secondary ms-auto">
            Мой профиль
          </router-link>
        </div>
      </div>

      <div class="row g-3 mb-4">
        <div v-for="stat in stats" :key="stat.label" class="col-6 col-lg-3">
          <div class="card h-100">
            <div class="card-body">
              <div class="text-muted small">{{ stat.label }}</div>
              <div class="fs-3 fw-semibold">{{ stat.value }}</div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="profile.bio" class="card mb-4">
        <div class="card-body">
          <h5 class="card-title">О себе</h5>
          <p class="mb-0" style="white-space: pre-line">{{ profile.bio }}</p>
        </div>
      </div>

      <div class="card">
        <div class="card-body">
          <h5 class="card-title">Контакты</h5>
          <p class="mb-1"><strong>Email:</strong> {{ profile.email || '—' }}</p>
          <p class="mb-1"><strong>Телефон:</strong> {{ profile.phone || '—' }}</p>
          <p class="mb-0"><strong>На сайте с:</strong> {{ formatDate(profile.member_since) }}</p>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getUser } from '@/api/users'

const route = useRoute()
const authStore = useAuthStore()

const loading = ref(true)
const error = ref('')
const profile = ref(null)

const isSelf = computed(
  () => !!profile.value && !!authStore.user && Number(profile.value.id) === Number(authStore.user.id),
)
const initials = computed(() => {
  if (!profile.value) return '?'
  const source = profile.value.full_name || profile.value.username || ''
  return source
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')
})
const stats = computed(() => {
  const data = profile.value?.stats || {}
  return [
    { label: 'Выполнено задач', value: data.tasks_completed ?? 0 },
    { label: 'Задач в работе', value: data.tasks_in_progress ?? 0 },
    { label: 'Откликов', value: data.responses_count ?? 0 },
    { label: 'Создано задач', value: data.tasks_created ?? 0 },
  ]
})

function formatDate(value) {
  return value ? new Date(value).toLocaleDateString('ru-RU') : '—'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await getUser(route.params.id)
    profile.value = response.data
  } catch (requestError) {
    error.value =
      requestError?.response?.status === 404
        ? 'Пользователь не найден.'
        : 'Не удалось загрузить профиль пользователя.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.avatar {
  width: 96px;
  height: 96px;
  object-fit: cover;
}
.avatar-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  background: #e9ecef;
  color: #495057;
  font-size: 2rem;
  font-weight: 600;
}
</style>
