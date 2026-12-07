import api from './axios'

export const getOpenDisputes = (status = 'open') => api.get(`/tasks/moderation/disputes/?status=${status}`)
export const getDisputeReport = (days = 30) => api.get(`/tasks/moderation/report/?days=${days}`)
export const resolveDispute = (id, data) => api.post(`/tasks/moderation/disputes/${id}/resolve/`, data)
export const openDispute = (taskId, reason) => api.post(`/tasks/${taskId}/dispute/`, { reason })
