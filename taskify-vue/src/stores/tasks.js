import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  getTasks,
  getTask,
  createTask,
  updateTask,
  deleteTask,
  publishTask,
  cancelTask,
  acceptTask,
  requestRevision,
  deliverTask,
  getTaskMaterials,
  openTaskDispute,
} from '@/api/tasks'
import { createResponse, getTaskResponses, acceptRejectResponse } from '@/api/responses'

export const useTasksStore = defineStore('tasks', () => {
  const items = ref([])
  const currentTask = ref(null)
  const responses = ref([])
  const materials = ref([])

  async function fetchTasks(role) {
    const res = await getTasks(role)
    items.value = res.data
    return res.data
  }

  async function fetchTasksWithFilters(params) {
    const res = await getTasks(null, params)
    items.value = res.data
    return res.data
  }

  async function fetchTasksWithRole(role) {
    const res = await getTasks(role)
    return res.data
  }

  async function fetchTask(id) {
    const res = await getTask(id)
    currentTask.value = res.data
    return res.data
  }

  function clearCurrent() {
    currentTask.value = null
    responses.value = []
    materials.value = []
  }

  async function create(data) {
    const res = await createTask(data)
    items.value.push(res.data)
    return res.data
  }

  async function update(id, data) {
    const res = await updateTask(id, data)
    const idx = items.value.findIndex((t) => t.id === id)
    if (idx !== -1) items.value[idx] = res.data
    if (currentTask.value?.id === id) currentTask.value = res.data
    return res.data
  }

  async function remove(id) {
    await deleteTask(id)
    items.value = items.value.filter((t) => t.id !== id)
    if (currentTask.value?.id === id) currentTask.value = null
  }

  // --- Статусы задачи ---
  async function publish(id) {
    const res = await publishTask(id)
    await fetchTask(id)
    return res.data
  }

  async function cancel(id, comment = '') {
    const res = await cancelTask(id, comment)
    await fetchTask(id)
    return res.data
  }

  async function accept(id) {
    const res = await acceptTask(id)
    await fetchTask(id)
    return res.data
  }

  async function revision(id, comment = '') {
    const res = await requestRevision(id, comment)
    await fetchTask(id)
    return res.data
  }

  async function deliver(id, formData) {
    const res = await deliverTask(id, formData)
    await fetchTask(id)
    await fetchMaterials(id)
    return res.data
  }

  async function fetchMaterials(id) {
    const res = await getTaskMaterials(id)
    materials.value = res.data
    return res.data
  }

  async function openDispute(id, reason) {
    const res = await openTaskDispute(id, reason)
    await fetchTask(id)
    return res.data
  }

  // --- Отклики ---
  async function fetchResponses(taskId) {
    const res = await getTaskResponses(taskId)
    responses.value = res.data
    return res.data
  }

  async function respond(taskId, data) {
    const res = await createResponse(taskId, data)
    await fetchTask(taskId)
    return res.data
  }

  async function acceptResponse(responseId, taskId) {
    const res = await acceptRejectResponse(responseId, 'accept')
    const id = taskId ?? currentTask.value?.id
    if (id) {
      await fetchResponses(id)
      await fetchTask(id)
    }
    return res.data
  }

  async function rejectResponse(responseId, taskId) {
    const res = await acceptRejectResponse(responseId, 'reject')
    const id = taskId ?? currentTask.value?.id
    if (id) {
      await fetchResponses(id)
      await fetchTask(id)
    }
    return res.data
  }

  return {
    items,
    currentTask,
    responses,
    materials,
    fetchTasks,
    fetchTasksWithFilters,
    fetchTasksWithRole,
    fetchTask,
    fetchMaterials,
    clearCurrent,
    create,
    update,
    remove,
    publish,
    cancel,
    accept,
    revision,
    deliver,
    openDispute,
    fetchResponses,
    respond,
    acceptResponse,
    rejectResponse,
  }
})
