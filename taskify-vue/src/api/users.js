import api from './axios'

export const getUser = (id) => api.get(`/users/${id}/`)
