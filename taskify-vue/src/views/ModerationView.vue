<template>
  <section class="container-fluid">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
      <div>
        <h1 class="h3 mb-1">Центр модерации</h1>
        <p class="text-muted mb-0">Рассмотрение споров и отчётность</p>
      </div>
      <label class="d-flex align-items-center gap-2">
        Период
        <select v-model.number="days" class="form-select form-select-sm" @change="loadReport">
          <option :value="7">7 дней</option>
          <option :value="30">30 дней</option>
          <option :value="90">90 дней</option>
        </select>
      </label>
    </div>

    <div v-if="error" class="alert alert-danger">{{ error }}</div>
    <div v-if="loading" class="text-muted py-4">Загрузка отчёта и споров…</div>

    <template v-else>
      <div class="row g-3 mb-4">
        <div v-for="metric in metrics" :key="metric.label" class="col-6 col-xl-3">
          <article class="card h-100">
            <div class="card-body">
              <div class="text-muted small">{{ metric.label }}</div>
              <div class="fs-3 fw-semibold">{{ metric.value }}</div>
            </div>
          </article>
        </div>
      </div>

      <div class="row g-3 mb-4">
        <div class="col-xl-8">
          <div class="card h-100">
            <div class="card-body">
              <h2 class="h5">Динамика споров</h2>
              <div v-if="report?.timeline?.length" class="chart-wrap">
                <svg viewBox="0 0 720 220" role="img" aria-label="График открытых и решённых споров">
                  <line x1="32" y1="190" x2="700" y2="190" stroke="#dee2e6" />
                  <polyline :points="linePoints('opened')" fill="none" stroke="#dc3545" stroke-width="3" />
                  <polyline :points="linePoints('resolved')" fill="none" stroke="#198754" stroke-width="3" />
                </svg>
                <div class="d-flex gap-3 small">
                  <span><i class="legend red"></i> Открыто</span>
                  <span><i class="legend green"></i> Решено</span>
                </div>
              </div>
              <p v-else class="text-muted">Нет данных за выбранный период.</p>
            </div>
          </div>
        </div>
        <div class="col-xl-4">
          <div class="card h-100">
            <div class="card-body">
              <h2 class="h5">Решения</h2>
              <div v-if="report?.decisions?.length" class="list-group list-group-flush">
                <div v-for="item in report.decisions" :key="item.decision" class="list-group-item d-flex justify-content-between px-0">
                  <span>{{ decisionLabels[item.decision] || item.decision }}</span>
                  <strong>{{ item.count }}</strong>
                </div>
              </div>
              <p v-else class="text-muted">Решений пока нет.</p>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-center mb-3">
            <h2 class="h5 mb-0">Открытые споры</h2>
            <button class="btn btn-outline-secondary btn-sm" @click="refresh">Обновить</button>
          </div>
          <div v-if="!disputes.length" class="text-muted py-3">Открытых споров нет.</div>
          <div v-for="dispute in disputes" :key="dispute.id" class="border rounded p-3 mb-3">
            <div class="d-flex flex-wrap justify-content-between gap-2">
              <div>
                <h3 class="h6 mb-1">#{{ dispute.task_id }} · {{ dispute.task_title }}</h3>
                <div class="small text-muted">
                  Заказчик: {{ dispute.client }} · Исполнитель: {{ dispute.executor || 'не назначен' }} ·
                  Открыл: {{ dispute.opened_by || 'пользователь удалён' }}
                </div>
              </div>
              <RouterLink class="btn btn-sm btn-outline-primary align-self-start" :to="`/tasks/${dispute.task_id}`">
                Открыть задачу
              </RouterLink>
            </div>
            <p class="my-3">{{ dispute.reason }}</p>
            <form class="row g-2" @submit.prevent="submitResolution(dispute)">
              <div class="col-md-3">
                <select v-model="forms[dispute.id].decision" class="form-select" required>
                  <option disabled value="">Выберите решение</option>
                  <option value="complete_task">Завершить задачу</option>
                  <option value="return_to_work">Вернуть в работу</option>
                  <option value="cancel_task">Отменить задачу</option>
                </select>
              </div>
              <div class="col-md">
                <input v-model="forms[dispute.id].resolution" class="form-control" placeholder="Обоснование решения" required maxlength="5000" />
              </div>
              <div class="col-md-auto">
                <button class="btn btn-primary" :disabled="savingId === dispute.id">
                  {{ savingId === dispute.id ? 'Сохранение…' : 'Зафиксировать решение' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { getDisputeReport, getOpenDisputes, resolveDispute } from '@/api/moderation'

const days = ref(30)
const report = ref(null)
const disputes = ref([])
const forms = reactive({})
const loading = ref(true)
const error = ref('')
const savingId = ref(null)
const decisionLabels = {
  complete_task: 'Завершить задачу',
  return_to_work: 'Вернуть в работу',
  cancel_task: 'Отменить задачу',
}
const metrics = computed(() => [
  { label: 'Споров за период', value: report.value?.total ?? 0 },
  { label: 'Открытых', value: report.value?.open ?? 0 },
  { label: 'Решено', value: report.value?.resolved ?? 0 },
  { label: 'Среднее время решения', value: `${report.value?.average_resolution_hours ?? 0} ч` },
])

function linePoints(key) {
  const values = report.value?.timeline || []
  if (!values.length) return ''
  const maximum = Math.max(1, ...values.map((item) => Math.max(item.opened, item.resolved)))
  return values
    .map((item, index) => {
      const x = 32 + (index / Math.max(1, values.length - 1)) * 668
      const y = 185 - (item[key] / maximum) * 160
      return `${x},${y}`
    })
    .join(' ')
}

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    const [reportResponse, disputesResponse] = await Promise.all([
      getDisputeReport(days.value),
      getOpenDisputes(),
    ])
    report.value = reportResponse.data
    disputes.value = disputesResponse.data
    for (const dispute of disputes.value) {
      if (!forms[dispute.id]) forms[dispute.id] = { decision: '', resolution: '' }
    }
  } catch (requestError) {
    error.value =
      requestError.response?.data?.detail ||
      requestError.response?.data?.status ||
      'Не удалось загрузить данные модерации.'
  } finally {
    loading.value = false
  }
}

const loadReport = refresh

async function submitResolution(dispute) {
  savingId.value = dispute.id
  error.value = ''
  try {
    await resolveDispute(dispute.id, forms[dispute.id])
    await refresh()
  } catch (requestError) {
    error.value = requestError.response?.data?.detail || 'Не удалось сохранить решение.'
  } finally {
    savingId.value = null
  }
}

onMounted(refresh)
</script>

<style scoped>
.chart-wrap svg {
  width: 100%;
  height: auto;
  min-height: 180px;
}
.legend {
  display: inline-block;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  margin-right: 4px;
}
.legend.red {
  background: #dc3545;
}
.legend.green {
  background: #198754;
}
</style>
