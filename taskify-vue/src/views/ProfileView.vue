<template>
  <div class="container mt-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
      <div>
        <h2 class="mb-1">Профиль</h2>
        <div class="text-muted">
          {{ user?.full_name || user?.username }} · {{ roleLabel }}
        </div>
      </div>
      <div class="d-flex gap-2">
        <button class="btn btn-outline-primary" @click="$router.push('/catalog')">Найти задачи</button>
        <button v-if="canCreateTask" class="btn btn-primary" @click="$router.push('/tasks/create')">
          Создать задачу
        </button>
      </div>
    </div>

    <div v-if="loading" class="text-muted py-4">Загрузка профиля…</div>
    <template v-else>
      <div v-if="error" class="alert alert-danger">{{ error }}</div>

      <div class="card mb-4">
        <div class="card-body">
          <div class="row g-3">
            <div class="col-md-6">
              <div class="text-muted small">Имя</div>
              <div>{{ user?.first_name || '—' }} {{ user?.last_name || '' }}</div>
            </div>
            <div class="col-md-6">
              <div class="text-muted small">Email</div>
              <div>{{ user?.email || '—' }}</div>
            </div>
            <div class="col-md-6">
              <div class="text-muted small">Телефон</div>
              <div>{{ user?.phone || '—' }}</div>
            </div>
            <div class="col-md-6">
              <div class="text-muted small">Роль</div>
              <div>{{ roleLabel }}</div>
            </div>
          </div>
        </div>
      </div>

      <ul v-if="tabs.length" class="nav nav-tabs mb-3">
        <li v-for="tab in tabs" :key="tab.key" class="nav-item">
          <button
            type="button"
            class="nav-link"
            :class="{ active: activeTab === tab.key }"
            @click="activeTab = tab.key"
          >
            {{ tab.label }} <span class="badge bg-secondary">{{ tab.count }}</span>
          </button>
        </li>
      </ul>

      <div v-if="tabs.length === 0" class="alert alert-info">
        Для роли «{{ roleLabel }}» личные задачи и отклики не предусмотрены.
        <router-link v-if="isModerator" to="/moderation">Перейти в модерацию</router-link>
      </div>

      <div v-else-if="activeTab === 'customer'">
        <TaskRow
          v-for="task in myTasks"
          :key="task.id"
          :task="task"
          :show-respond-button="false"
          @edit="editTask"
          @delete="deleteTask"
        />
        <p v-if="myTasks.length === 0" class="text-muted py-3">
          Вы ещё не создавали задачи. Нажмите «Создать задачу», чтобы опубликовать первую.
        </p>
      </div>

      <div v-else-if="activeTab === 'executor'">
        <TaskRow
          v-for="task in executorTasks"
          :key="task.id"
          :task="task"
          :show-respond-button="false"
        />
        <p v-if="executorTasks.length === 0" class="text-muted py-3">
          У вас пока нет задач, на которых вы назначены исполнителем.
        </p>
      </div>

      <div v-else>
        <div v-for="response in responses" :key="response.id" class="border-bottom py-3">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div>
              <template v-if="response.task">
                <router-link
                  v-if="canOpenResponseTask(response)"
                  :to="`/tasks/${response.task.id}`"
                  class="fw-semibold"
                >
                  {{ response.task.title }}
                </router-link>
                <span v-else class="fw-semibold">{{ response.task.title }}</span>
              </template>
              <span class="badge ms-2" :class="responseStatusClass(response.status)">
                {{ response.status_display || responseStatusLabel(response.status) }}
              </span>
              <span v-if="response.task" class="badge ms-1" :class="taskStatusClass(response.task.status)">
                {{ taskStatusLabel(response.task.status) }}
              </span>
            </div>
            <span class="text-muted">{{ response.proposed_price }} ₽</span>
          </div>
          <div class="small text-muted mt-1">{{ response.comment }}</div>
        </div>
        <p v-if="responses.length === 0" class="text-muted py-3">
          Вы ещё не откликались на задачи. Загляните в <router-link to="/catalog">каталог</router-link>.
        </p>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useTasksStore } from '@/stores/tasks'
import { useResponsesStore } from '@/stores/responses'
import TaskRow from '@/components/TaskRow.vue'

const authStore = useAuthStore()
const tasksStore = useTasksStore()
const responsesStore = useResponsesStore()
const router = useRouter()

const activeTab = ref('')
const loading = ref(true)
const error = ref('')
const myTasks = ref([])
const executorTasks = ref([])

const user = computed(() => authStore.user)
const responses = computed(() => responsesStore.items)
const canCreateTask = computed(() => authStore.canCreateTask)
const isModerator = computed(() => authStore.isModerator)
const isCustomerRole = computed(() => authStore.isCustomer)
const isExecutorRole = computed(() => authStore.isExecutor)

const roleLabel = computed(() => {
  const base =
    { customer: 'Заказчик', executor: 'Исполнитель', moderator: 'Модератор' }[user.value?.role] ||
    'Не определена'
  return authStore.isSuperuser ? `${base} (администратор)` : base
})

const tabs = computed(() => {
  const result = []
  // Показываем раздел, если он соответствует роли или у пользователя уже есть
  // данные (например, задачи, созданные до введения строгих ролей).
  if (isCustomerRole.value || myTasks.value.length > 0) {
    result.push({ key: 'customer', label: 'Мои заказы', count: myTasks.value.length })
  }
  if (isExecutorRole.value || executorTasks.value.length > 0 || responses.value.length > 0) {
    result.push({ key: 'executor', label: 'Задачи исполнителя', count: executorTasks.value.length })
    result.push({ key: 'responses', label: 'Мои отклики', count: responses.value.length })
  }
  return result
})

const RESPONSE_STATUS = {
  pending: { label: 'Рассматривается', className: 'bg-warning text-dark' },
  accepted: { label: 'Принят', className: 'bg-success' },
  rejected: { label: 'Отклонён', className: 'bg-secondary' },
}
const TASK_STATUS = {
  draft: { label: 'Черновик', className: 'bg-secondary' },
  search: { label: 'Поиск исполнителя', className: 'bg-info text-dark' },
  work: { label: 'В работе', className: 'bg-primary' },
  delivered: { label: 'Сдача результата', className: 'bg-info text-dark' },
  review: { label: 'Приёмка', className: 'bg-warning text-dark' },
  closed: { label: 'Закрыт', className: 'bg-success' },
  dispute: { label: 'Оспаривание', className: 'bg-danger' },
  cancelled: { label: 'Отменён', className: 'bg-dark' },
}

function responseStatusLabel(value) {
  return RESPONSE_STATUS[value]?.label || value
}
function responseStatusClass(value) {
  return RESPONSE_STATUS[value]?.className || 'bg-secondary'
}
function taskStatusLabel(value) {
  return TASK_STATUS[value]?.label || value
}
function taskStatusClass(value) {
  return TASK_STATUS[value]?.className || 'bg-secondary'
}
function canOpenResponseTask(response) {
  if (!response.task) return false
  // Отклонённый отклик на уже начатую/закрытую задачу исполнителю недоступен.
  return response.status === 'accepted' || response.task.status === 'search'
}

async function loadProfile() {
  loading.value = true
  error.value = ''
  try {
    await authStore.fetchUser()
    const [created, assigned] = await Promise.all([
      tasksStore.fetchTasksWithRole('customer'),
      tasksStore.fetchTasksWithRole('executor_my'),
    ])
    myTasks.value = created
    executorTasks.value = assigned
    await responsesStore.fetchMyResponses()
    activeTab.value = tabs.value[0]?.key || ''
  } catch (requestError) {
    error.value = requestError?.response?.data?.detail || 'Не удалось загрузить профиль.'
  } finally {
    loading.value = false
  }
}

onMounted(loadProfile)

function editTask(task) {
  router.push(`/tasks/${task.id}/edit`)
}

async function deleteTask(task) {
  if (!window.confirm(`Удалить задачу «${task.title}»?`)) return
  try {
    await tasksStore.remove(task.id)
    myTasks.value = myTasks.value.filter((item) => item.id !== task.id)
  } catch (requestError) {
    error.value = requestError?.response?.data?.detail || 'Не удалось удалить задачу.'
  }
}
</script>
