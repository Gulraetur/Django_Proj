<template>
  <div class="task-row d-flex align-items-stretch py-3 px-4 border-bottom">
    <div class="flex-grow-1 d-flex flex-column justify-content-center">
      <div class="d-flex align-items-center gap-2 flex-wrap">
        <router-link :to="`/tasks/${task.id}`" class="text-decoration-none text-dark fw-bold h5 mb-0">
          {{ task.title }}
        </router-link>
        <span v-if="showStatus" class="badge" :class="statusClass">{{ statusLabel }}</span>
      </div>
      <p class="mb-0 text-muted small mt-1">
        {{ task.description || 'Описание отсутствует' }}
      </p>
      <p v-if="task.executor" class="mb-0 text-muted small">
        Исполнитель: {{ displayName(task.executor) }}
      </p>
    </div>

    <div class="d-flex flex-column align-items-end justify-content-between ms-4">
      <span class="fw-bold text-success fs-5">{{ task.budget }} ₽</span>
      <div class="text-nowrap">
        <button v-if="showRespondButton" class="btn btn-primary btn-sm me-2" @click.stop="$emit('respond', task)">
          Откликнуться
        </button>
        <button v-if="canManage" class="btn btn-outline-secondary btn-sm me-1" title="Редактировать" @click.stop="$emit('edit', task)">
          ✏️
        </button>
        <button v-if="canManage" class="btn btn-outline-danger btn-sm" title="Удалить" @click.stop="$emit('delete', task)">
          🗑️
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({
  task: { type: Object, required: true },
  showRespondButton: { type: Boolean, default: false },
  showStatus: { type: Boolean, default: true },
})

defineEmits(['respond', 'edit', 'delete'])

const authStore = useAuthStore()
const isOwner = computed(() => {
  const user = authStore.user
  if (!user || !props.task.client) return false
  return Number(user.id) === Number(props.task.client.id)
})
const canManage = computed(
  () => isOwner.value && ['draft', 'search'].includes(props.task.status),
)

const STATUS_LABELS = {
  draft: 'Черновик',
  search: 'Поиск исполнителя',
  work: 'В работе',
  delivered: 'Сдача результата',
  review: 'Приёмка',
  closed: 'Закрыт',
  dispute: 'Оспаривание',
  cancelled: 'Отменён',
}
const STATUS_CLASSES = {
  draft: 'bg-secondary',
  search: 'bg-info text-dark',
  work: 'bg-primary',
  delivered: 'bg-info text-dark',
  review: 'bg-warning text-dark',
  closed: 'bg-success',
  dispute: 'bg-danger',
  cancelled: 'bg-dark',
}
const statusLabel = computed(() => STATUS_LABELS[props.task.status] || props.task.status)
const statusClass = computed(() => STATUS_CLASSES[props.task.status] || 'bg-secondary')

function displayName(person) {
  if (!person) return '—'
  if (person.full_name) return person.full_name
  const full = [person.first_name, person.last_name].filter(Boolean).join(' ')
  return full || person.username || 'Пользователь'
}
</script>

<style scoped>
.task-row:hover {
  background-color: #f8f9fa;
  transition: background-color 0.15s;
}
</style>
