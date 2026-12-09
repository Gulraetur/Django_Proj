<template>
  <div class="container mt-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
      <div>
        <h1 class="mb-0">Каталог задач</h1>
        <p class="text-muted mb-0">Здесь показаны только задачи, на которые ещё ищут исполнителя.</p>
      </div>
      <button v-if="canCreateTask" class="btn btn-primary" @click="$router.push('/tasks/create')">
        Создать задачу
      </button>
    </div>

    <div class="row g-2 my-3">
      <div class="col-md-4">
        <input v-model="filters.search" class="form-control" placeholder="Поиск по названию" @input="applyFilters" />
      </div>
      <div class="col-md-3">
        <select v-model="filters.category" class="form-select" @change="applyFilters">
          <option value="">Все категории</option>
          <option v-for="cat in categories" :key="cat" :value="cat">{{ cat }}</option>
        </select>
      </div>
      <div class="col-md-2">
        <input v-model="filters.minBudget" type="number" class="form-control" placeholder="Бюджет от" @input="applyFilters" />
      </div>
      <div class="col-md-2">
        <input v-model="filters.maxBudget" type="number" class="form-control" placeholder="Бюджет до" @input="applyFilters" />
      </div>
    </div>

    <div v-if="loading" class="text-muted py-4">Загрузка…</div>
    <div v-else>
      <TaskRow
        v-for="task in tasks"
        :key="task.id"
        :task="task"
        :show-respond-button="showRespondButton(task)"
        @respond="handleRespond"
        @edit="editTask"
        @delete="deleteTask"
      />
      <p v-if="tasks.length === 0" class="text-muted py-4">Нет задач, соответствующих фильтрам.</p>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTasksStore } from '@/stores/tasks'
import { useAuthStore } from '@/stores/auth'
import TaskRow from '@/components/TaskRow.vue'

const tasksStore = useTasksStore()
const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const loading = ref(true)

const user = computed(() => authStore.user)
const canCreateTask = computed(() => authStore.canCreateTask)
const tasks = computed(() => tasksStore.items)

const filters = ref({
  search: '',
  category: '',
  minBudget: '',
  maxBudget: '',
})

const categories = ['IT', 'Дизайн', 'Маркетинг', 'Разработка', 'Другое']

async function applyFilters() {
  loading.value = true
  try {
    const params = new URLSearchParams()
    if (filters.value.search) params.append('search', filters.value.search)
    if (filters.value.category) params.append('category', filters.value.category)
    if (filters.value.minBudget) params.append('min_budget', filters.value.minBudget)
    if (filters.value.maxBudget) params.append('max_budget', filters.value.maxBudget)
    await tasksStore.fetchTasksWithFilters(params.toString())
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  if (route.query.search) filters.value.search = String(route.query.search)
  await applyFilters()
})

function showRespondButton(task) {
  return (
    !!user.value &&
    authStore.canRespond &&
    task.status === 'search' &&
    Number(task.client?.id) !== Number(user.value.id) &&
    !task.my_response
  )
}

function handleRespond(task) {
  router.push(`/tasks/${task.id}`)
}

function editTask(task) {
  router.push(`/tasks/${task.id}/edit`)
}

async function deleteTask(task) {
  if (!window.confirm(`Удалить задачу «${task.title}»?`)) return
  await tasksStore.remove(task.id)
}
</script>
