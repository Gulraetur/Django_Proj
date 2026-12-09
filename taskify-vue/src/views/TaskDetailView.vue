<template>
  <div class="container mt-4">
    <div v-if="loading" class="text-muted text-center py-5">Загрузка задачи…</div>
    <div v-else-if="loadError" class="alert alert-danger">{{ loadError }}</div>

    <template v-else-if="task">
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2">
        <div>
          <h2 class="mb-1">{{ task.title }}</h2>
          <div class="text-muted small">
            Задача #{{ task.id }} · создана {{ formatDate(task.created_at) }}
          </div>
        </div>
        <span class="badge fs-6" :class="statusClass(task.status)">{{ statusLabel(task.status) }}</span>
      </div>

      <div v-if="feedback" class="alert mt-3 mb-0" :class="feedback.type === 'error' ? 'alert-danger' : 'alert-success'">
        {{ feedback.text }}
      </div>

      <div class="row mt-4 g-4">
        <div class="col-lg-8">
          <!-- Описание и параметры -->
          <div class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">Описание</h5>
              <p class="mb-4" style="white-space: pre-line">{{ task.description || 'Описание не указано.' }}</p>
              <dl class="row mb-0">
                <dt class="col-sm-3">Бюджет</dt>
                <dd class="col-sm-9">{{ task.budget }} ₽</dd>
                <dt class="col-sm-3">Дедлайн</dt>
                <dd class="col-sm-9">{{ formatDate(task.deadline) }}</dd>
                <dt class="col-sm-3">Категория</dt>
                <dd class="col-sm-9">{{ task.category || '—' }}</dd>
                <dt class="col-sm-3">Заказчик</dt>
                <dd class="col-sm-9">
                  <router-link v-if="task.client" :to="`/users/${task.client.id}`">
                    {{ displayName(task.client) }}
                  </router-link>
                  <span v-else>—</span>
                </dd>
                <dt class="col-sm-3">Исполнитель</dt>
                <dd class="col-sm-9">
                  <router-link v-if="task.executor" :to="`/users/${task.executor.id}`">
                    {{ displayName(task.executor) }}
                  </router-link>
                  <span v-else class="text-muted">Не назначен</span>
                </dd>
              </dl>
            </div>
          </div>

          <!-- Спор -->
          <div v-if="activeDispute" class="card border-warning mb-4">
            <div class="card-body">
              <h5 class="card-title text-warning-emphasis">Задача на оспаривании</h5>
              <p class="mb-2"><strong>Причина:</strong> {{ activeDispute.reason }}</p>
              <p class="mb-0 small text-muted">
                Открыл(а) {{ displayName(activeDispute.opened_by) }} · {{ formatDate(activeDispute.opened_at) }}.
                Ожидает решения модератора.
              </p>
            </div>
          </div>
          <div v-else-if="lastResolvedDispute" class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">Решение модератора по спору</h5>
              <p class="mb-1"><strong>Решение:</strong> {{ decisionLabel(lastResolvedDispute.decision) }}</p>
              <p v-if="lastResolvedDispute.resolution" class="mb-1">
                <strong>Комментарий:</strong> {{ lastResolvedDispute.resolution }}
              </p>
              <p class="mb-0 small text-muted">{{ formatDate(lastResolvedDispute.resolved_at) }}</p>
            </div>
          </div>

          <!-- Сдача результата -->
          <div v-if="isAssignedExecutor && task.status === 'work'" class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">Сдать результат</h5>
              <form @submit.prevent="submitResult">
                <div class="mb-3">
                  <label for="resultTitle" class="form-label">Название</label>
                  <input id="resultTitle" v-model="resultTitle" class="form-control" placeholder="Например: готовый макет" required />
                </div>
                <div class="mb-3">
                  <label for="resultFile" class="form-label">Файл</label>
                  <input id="resultFile" type="file" class="form-control" @change="handleFileUpload" />
                </div>
                <div class="mb-3">
                  <label for="resultUrl" class="form-label">Или ссылка</label>
                  <input id="resultUrl" v-model="resultUrl" class="form-control" placeholder="https://…" />
                </div>
                <button type="submit" class="btn btn-success" :disabled="submitting">Отправить результат</button>
              </form>
            </div>
          </div>
          <div v-else-if="isAssignedExecutor && task.status === 'review'" class="alert alert-info">
            Результат отправлен. Ожидайте решения заказчика.
          </div>

          <!-- Материалы -->
          <div v-if="materials.length" class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">Результаты</h5>
              <ul class="list-group list-group-flush">
                <li v-for="material in materials" :key="material.id" class="list-group-item px-0">
                  <div class="d-flex flex-wrap justify-content-between gap-2">
                    <strong>{{ material.title }}</strong>
                    <span class="text-muted small">{{ formatDate(material.created_at) }}</span>
                  </div>
                  <div class="mt-1">
                    <a v-if="material.result_file" :href="material.result_file" target="_blank" rel="noopener" class="me-3">Скачать файл</a>
                    <a v-if="material.url" :href="material.url" target="_blank" rel="noopener">Открыть ссылку</a>
                  </div>
                </li>
              </ul>
            </div>
          </div>

          <!-- Отклики -->
          <div v-if="canViewResponses" class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">
                Отклики <span class="badge bg-secondary">{{ responses.length }}</span>
              </h5>
              <p v-if="!responses.length" class="text-muted mb-0">Пока никто не откликнулся.</p>
              <div v-for="response in responses" :key="response.id" class="border-top py-3">
                <div class="d-flex flex-wrap justify-content-between gap-2">
                  <div>
                    <router-link
                      v-if="response.executor"
                      :to="`/users/${response.executor.id}`"
                      class="fw-semibold"
                    >
                      {{ displayName(response.executor) }}
                    </router-link>
                    <span class="badge ms-2" :class="responseStatusClass(response.status)">
                      {{ response.status_display || responseStatusLabel(response.status) }}
                    </span>
                    <div class="small text-muted">
                      Предлагает {{ response.proposed_price }} ₽ · срок {{ formatDate(response.proposed_deadline) }}
                    </div>
                  </div>
                  <div v-if="isClient && task.status === 'search' && response.status === 'pending'" class="d-flex gap-2 align-items-start">
                    <button class="btn btn-success btn-sm" :disabled="submitting" @click="acceptResponse(response)">Принять</button>
                    <button class="btn btn-outline-danger btn-sm" :disabled="submitting" @click="rejectResponse(response)">Отклонить</button>
                  </div>
                  <span v-else-if="response.status === 'accepted'" class="text-success small align-self-start">Исполнитель назначен</span>
                </div>
                <p v-if="response.comment" class="mt-2 mb-1 small">{{ response.comment }}</p>
                <router-link v-if="response.executor" :to="`/users/${response.executor.id}`" class="small">
                  Посмотреть профиль исполнителя →
                </router-link>
              </div>
            </div>
          </div>

          <!-- История -->
          <div v-if="history.length" class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">История задачи</h5>
              <ul class="list-unstyled mb-0">
                <li v-for="item in history" :key="item.id" class="border-top py-2">
                  <span class="badge bg-light text-dark">
                    {{ statusLabel(item.from_status) }} → {{ statusLabel(item.to_status) }}
                  </span>
                  <span class="text-muted small ms-2">{{ formatDate(item.created_at) }}</span>
                  <span v-if="item.changed_by" class="small ms-2">· {{ displayName(item.changed_by) }}</span>
                  <div v-if="item.comment" class="small mt-1">{{ item.comment }}</div>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div class="col-lg-4">
          <div class="card mb-4">
            <div class="card-body">
              <h5 class="card-title">Действия</h5>
              <div class="d-grid gap-2">
                <button
                  v-if="isClient && task.status === 'draft'"
                  class="btn btn-success"
                  :disabled="submitting"
                  @click="publish"
                >
                  Опубликовать (начать поиск исполнителя)
                </button>
                <button v-if="isClient && canEdit" class="btn btn-outline-primary" @click="editTask">
                  Редактировать
                </button>
                <button v-if="isClient && canEdit" class="btn btn-outline-danger" @click="deleteTask">
                  Удалить
                </button>
                <button v-if="isClient && canEdit" class="btn btn-outline-warning" :disabled="submitting" @click="cancelTask">
                  Отменить задачу
                </button>
                <button v-if="canRespond" class="btn btn-primary" @click="openResponseModal">
                  Откликнуться
                </button>
                <template v-if="isClient && task.status === 'review'">
                  <button class="btn btn-success" :disabled="submitting" @click="acceptTask">
                    Подтвердить выполнение
                  </button>
                  <button class="btn btn-warning" :disabled="submitting" @click="openRevisionModal">
                    Отправить на доработку
                  </button>
                </template>
                <button v-if="canDispute" class="btn btn-outline-danger" @click="openDisputeModal">
                  Оспорить у модератора
                </button>
              </div>

              <div v-if="myResponse" class="alert alert-info mt-3 mb-0">
                <div class="fw-semibold">Ваш отклик: {{ myResponse.status_display || responseStatusLabel(myResponse.status) }}</div>
                <div class="small">Цена: {{ myResponse.proposed_price }} ₽ · срок: {{ formatDate(myResponse.proposed_deadline) }}</div>
                <div v-if="myResponse.comment" class="small mt-1">{{ myResponse.comment }}</div>
              </div>

              <p v-if="!hasActions" class="text-muted mb-0">Для вас сейчас нет доступных действий.</p>
            </div>
          </div>

          <div v-if="canDispute" class="card border-danger-subtle">
            <div class="card-body">
              <h6 class="card-title">Что-то пошло не так?</h6>
              <p class="small text-muted mb-0">
                Заказчик и исполнитель могут передать спор модератору. Модератор решит, закрыть задачу,
                вернуть её в работу или отменить.
              </p>
            </div>
          </div>
        </div>
      </div>

      <!-- Модальное окно отклика -->
      <div v-if="showResponseModal" class="modal-overlay" @click.self="closeModals">
        <div class="modal-content">
          <h4>Отклик на задачу</h4>
          <p class="text-muted small">{{ task.title }}</p>
          <div class="mb-3">
            <label for="proposedPrice" class="form-label">Предлагаемая цена, ₽</label>
            <input id="proposedPrice" v-model.number="responseForm.proposed_price" type="number" min="1" class="form-control" />
          </div>
          <div class="mb-3">
            <label for="proposedDeadline" class="form-label">Срок выполнения</label>
            <input id="proposedDeadline" v-model="responseForm.proposed_deadline" type="datetime-local" class="form-control" />
          </div>
          <div class="mb-3">
            <label for="responseComment" class="form-label">Сопроводительное письмо</label>
            <textarea
              id="responseComment"
              v-model="responseForm.comment"
              class="form-control"
              rows="4"
              placeholder="Опишите, почему вы подходите для этой задачи…"
            ></textarea>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button class="btn btn-secondary" @click="closeModals">Отмена</button>
            <button class="btn btn-primary" :disabled="submitting" @click="submitResponse">Отправить</button>
          </div>
        </div>
      </div>

      <!-- Модальное окно спора -->
      <div v-if="showDisputeModal" class="modal-overlay" @click.self="closeModals">
        <div class="modal-content">
          <h4>Оспорить задачу</h4>
          <p class="text-muted small">
            Опишите проблему. Спор увидят модераторы, задача перейдёт в статус «Оспаривание».
          </p>
          <div class="mb-3">
            <label for="disputeReason" class="form-label">Причина спора</label>
            <textarea id="disputeReason" v-model="disputeReason" class="form-control" rows="4" placeholder="Что не так с задачей?"></textarea>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button class="btn btn-secondary" @click="closeModals">Отмена</button>
            <button class="btn btn-danger" :disabled="submitting" @click="submitDispute">Отправить модератору</button>
          </div>
        </div>
      </div>

      <!-- Модальное окно доработки -->
      <div v-if="showRevisionModal" class="modal-overlay" @click.self="closeModals">
        <div class="modal-content">
          <h4>Отправить на доработку</h4>
          <p class="text-muted small">Задача вернётся исполнителю в статус «В работе».</p>
          <div class="mb-3">
            <label for="revisionComment" class="form-label">Что нужно исправить</label>
            <textarea id="revisionComment" v-model="revisionComment" class="form-control" rows="4" placeholder="Опишите замечания исполнителю…"></textarea>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button class="btn btn-secondary" @click="closeModals">Отмена</button>
            <button class="btn btn-warning" :disabled="submitting" @click="submitRevision">На доработку</button>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useTasksStore } from '@/stores/tasks'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const tasksStore = useTasksStore()

const loading = ref(true)
const loadError = ref('')
const submitting = ref(false)
const feedback = ref(null)

const task = computed(() => tasksStore.currentTask)
const responses = computed(() => tasksStore.responses)
const materials = computed(() => tasksStore.materials)
const user = computed(() => authStore.user)
const isModerator = computed(() => authStore.isModerator)

const isClient = computed(
  () => !!task.value?.client && !!user.value && task.value.client.id === user.value.id,
)
const isAssignedExecutor = computed(
  () => !!task.value?.executor && !!user.value && task.value.executor.id === user.value.id,
)
const isParticipant = computed(() => isClient.value || isAssignedExecutor.value)

const myResponse = computed(() => task.value?.my_response || null)
const activeDispute = computed(
  () => (task.value?.disputes || []).find((dispute) => dispute.status === 'open') || null,
)
const lastResolvedDispute = computed(
  () => (task.value?.disputes || []).find((dispute) => dispute.status === 'resolved') || null,
)

const canViewResponses = computed(() => isClient.value || isModerator.value)
const canEdit = computed(() => !!task.value && ['draft', 'search'].includes(task.value.status))
const canRespond = computed(
  () =>
    !!task.value &&
    !!user.value &&
    authStore.canRespond &&
    !isClient.value &&
    task.value.status === 'search' &&
    !myResponse.value,
)
const canDispute = computed(
  () =>
    isParticipant.value &&
    !!task.value &&
    ['work', 'review'].includes(task.value.status) &&
    !activeDispute.value,
)
const hasActions = computed(() => {
  if (!task.value) return false
  const clientActions = isClient.value && (canEdit.value || task.value.status === 'review')
  const executorActions = isAssignedExecutor.value && task.value.status === 'work'
  return (
    clientActions ||
    executorActions ||
    canRespond.value ||
    canDispute.value ||
    !!myResponse.value
  )
})
const history = computed(() => [...(task.value?.history || [])].reverse())

const showResponseModal = ref(false)
const showDisputeModal = ref(false)
const showRevisionModal = ref(false)
const disputeReason = ref('')
const revisionComment = ref('')
const responseForm = reactive({
  proposed_price: 0,
  proposed_deadline: '',
  comment: '',
})

const resultTitle = ref('')
const resultFile = ref(null)
const resultUrl = ref('')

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

function statusLabel(value) {
  return STATUS_LABELS[value] || value
}
function statusClass(value) {
  return STATUS_CLASSES[value] || 'bg-secondary'
}
function responseStatusLabel(value) {
  return { pending: 'Рассматривается', accepted: 'Принят', rejected: 'Отклонён' }[value] || value
}
function responseStatusClass(value) {
  return {
    pending: 'bg-warning text-dark',
    accepted: 'bg-success',
    rejected: 'bg-secondary',
  }[value] || 'bg-secondary'
}
function decisionLabel(value) {
  return {
    complete_task: 'Завершить задачу',
    return_to_work: 'Вернуть в работу',
    cancel_task: 'Отменить задачу',
  }[value] || value || '—'
}
function displayName(person) {
  if (!person) return '—'
  if (person.full_name) return person.full_name
  const full = [person.first_name, person.last_name].filter(Boolean).join(' ')
  return full || person.username || 'Пользователь'
}
function formatDate(value) {
  return value ? new Date(value).toLocaleString('ru-RU') : '—'
}
function toLocalInput(value) {
  if (!value) return ''
  const date = new Date(value)
  const pad = (number) => String(number).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}
function errorText(error) {
  const data = error?.response?.data
  if (!data) return 'Не удалось выполнить действие. Попробуйте ещё раз.'
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  return Object.values(data)
    .flat()
    .map((item) => (Array.isArray(item) ? item.join(' ') : item))
    .join(' ')
}
function notify(type, text) {
  feedback.value = { type, text }
}

async function load() {
  loading.value = true
  loadError.value = ''
  feedback.value = null
  tasksStore.clearCurrent()
  try {
    await tasksStore.fetchTask(route.params.id)
    await tasksStore.fetchMaterials(route.params.id).catch(() => {})
    if (canViewResponses.value) {
      await tasksStore.fetchResponses(route.params.id).catch(() => {})
    }
  } catch (error) {
    loadError.value =
      error?.response?.status === 404
        ? 'Задача не найдена или у вас нет к ней доступа.'
        : 'Не удалось загрузить задачу.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(() => route.params.id, load)

function closeModals() {
  showResponseModal.value = false
  showDisputeModal.value = false
  showRevisionModal.value = false
}

function editTask() {
  router.push(`/tasks/${task.value.id}/edit`)
}

async function deleteTask() {
  if (!window.confirm('Удалить задачу? Действие необратимо.')) return
  try {
    await tasksStore.remove(task.value.id)
    router.push('/profile')
  } catch (error) {
    notify('error', errorText(error))
  }
}

async function cancelTask() {
  if (!window.confirm('Отменить задачу? Она больше не будет видна в каталоге.')) return
  submitting.value = true
  try {
    await tasksStore.cancel(task.value.id)
    notify('success', 'Задача отменена.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

async function publish() {
  if (!window.confirm('Опубликовать задачу? Она станет доступна исполнителям.')) return
  submitting.value = true
  try {
    await tasksStore.publish(task.value.id)
    notify('success', 'Задача опубликована — теперь исполнители могут откликаться.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

function openResponseModal() {
  responseForm.proposed_price = Number(task.value.budget) || 0
  responseForm.proposed_deadline = toLocalInput(task.value.deadline)
  responseForm.comment = ''
  showResponseModal.value = true
}

async function submitResponse() {
  if (!responseForm.proposed_price || responseForm.proposed_price <= 0) {
    notify('error', 'Укажите цену больше нуля.')
    return
  }
  if (!responseForm.proposed_deadline) {
    notify('error', 'Укажите срок выполнения.')
    return
  }
  submitting.value = true
  try {
    await tasksStore.respond(task.value.id, {
      proposed_price: responseForm.proposed_price,
      proposed_deadline: new Date(responseForm.proposed_deadline).toISOString(),
      comment: responseForm.comment.trim() || 'Готов выполнить задачу.',
    })
    showResponseModal.value = false
    notify('success', 'Отклик отправлен заказчику.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

async function acceptResponse(response) {
  if (!window.confirm(`Принять отклик ${displayName(response.executor)}? Остальные отклики будут отклонены.`)) return
  submitting.value = true
  try {
    await tasksStore.acceptResponse(response.id, task.value.id)
    notify('success', 'Исполнитель назначен, задача перешла в работу.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

async function rejectResponse(response) {
  if (!window.confirm(`Отклонить отклик ${displayName(response.executor)}?`)) return
  submitting.value = true
  try {
    await tasksStore.rejectResponse(response.id, task.value.id)
    notify('success', 'Отклик отклонён.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

async function acceptTask() {
  if (!window.confirm('Подтвердить выполнение и закрыть задачу?')) return
  submitting.value = true
  try {
    await tasksStore.accept(task.value.id)
    notify('success', 'Задача закрыта. Спасибо!')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

function openRevisionModal() {
  revisionComment.value = ''
  showRevisionModal.value = true
}

async function submitRevision() {
  submitting.value = true
  try {
    await tasksStore.revision(task.value.id, revisionComment.value.trim())
    showRevisionModal.value = false
    notify('success', 'Задача возвращена исполнителю на доработку.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

function openDisputeModal() {
  disputeReason.value = ''
  showDisputeModal.value = true
}

async function submitDispute() {
  const reason = disputeReason.value.trim()
  if (reason.length < 5) {
    notify('error', 'Опишите причину спора (минимум 5 символов).')
    return
  }
  submitting.value = true
  try {
    await tasksStore.openDispute(task.value.id, reason)
    showDisputeModal.value = false
    notify('success', 'Спор передан модераторам.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}

function handleFileUpload(event) {
  resultFile.value = event.target.files[0] || null
}

async function submitResult() {
  if (!resultTitle.value.trim()) {
    notify('error', 'Укажите название результата.')
    return
  }
  if (!resultFile.value && !resultUrl.value.trim()) {
    notify('error', 'Загрузите файл или укажите ссылку.')
    return
  }

  const formData = new FormData()
  formData.append('title', resultTitle.value.trim())
  if (resultFile.value) formData.append('result_file', resultFile.value)
  if (resultUrl.value.trim()) formData.append('url', resultUrl.value.trim())

  submitting.value = true
  try {
    await tasksStore.deliver(task.value.id, formData)
    resultTitle.value = ''
    resultFile.value = null
    resultUrl.value = ''
    notify('success', 'Результат отправлен заказчику на проверку.')
  } catch (error) {
    notify('error', errorText(error))
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  z-index: 1000;
}
.modal-content {
  background: white;
  padding: 2rem;
  border-radius: 8px;
  width: 100%;
  max-width: 520px;
  max-height: 90vh;
  overflow-y: auto;
}
</style>
