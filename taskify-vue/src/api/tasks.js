import api from './axios'

export const getTasks = (role, params = '') => {
  const query = new URLSearchParams(params)
  if (role) query.set('role', role)
  const qs = query.toString()
  return api.get(qs ? `/tasks/?${qs}` : '/tasks/')
}
export const getTask = (id) => api.get(`/tasks/${id}/`)
export const createTask = (data) => api.post('/tasks/', data)
export const updateTask = (id, data) => api.put(`/tasks/${id}/`, data)
export const deleteTask = (id) => api.delete(`/tasks/${id}/`)

export const publishTask = (id) => api.post(`/tasks/${id}/publish/`)
export const cancelTask = (id, comment = '') => api.post(`/tasks/${id}/cancel/`, { comment })
export const acceptTask = (id) => api.post(`/tasks/${id}/accept/`)
export const requestRevision = (id, comment = '') => api.post(`/tasks/${id}/revision/`, { comment })
export const deliverTask = (id, formData) =>
  api.post(`/tasks/${id}/deliver/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
export const getTaskMaterials = (id) => api.get(`/tasks/${id}/materials/`)
export const openTaskDispute = (id, reason) => api.post(`/tasks/${id}/dispute/`, { reason })
