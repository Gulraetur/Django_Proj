import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getMyResponses } from '@/api/responses'

export const useResponsesStore = defineStore('responses', () => {
  const items = ref([])

  async function fetchMyResponses() {
    const res = await getMyResponses()
    items.value = res.data
  }

  function hasResponded(taskId) {
    return items.value.some((response) => {
      const id = response.task && typeof response.task === 'object' ? response.task.id : response.task
      return Number(id) === Number(taskId)
    })
  }

  return { items, fetchMyResponses, hasResponded }
})
