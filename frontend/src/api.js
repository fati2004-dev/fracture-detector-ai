import axios from 'axios'

// Empty base = same origin (Vite proxies /api to Flask). Override with VITE_API_URL.
export const API_BASE = import.meta.env.VITE_API_URL || ''
export const fileUrl = (path) => `${API_BASE}${path}`

const http = axios.create({ baseURL: API_BASE })

const message = (err) =>
  err?.response?.data?.error || (err?.response ? `Server error (${err.response.status})` : 'Cannot reach the analysis server. Is the backend running?')

export async function getHealth() {
  const { data } = await http.get('/api/health')
  return data
}

export async function analyze(formData, onProgress) {
  try {
    const { data } = await http.post('/api/analyze', formData, {
      onUploadProgress: (e) => e.total && onProgress?.(Math.round((e.loaded / e.total) * 100)),
    })
    return data
  } catch (err) {
    throw new Error(message(err))
  }
}

export async function listStudies() {
  try {
    return (await http.get('/api/studies')).data
  } catch (err) {
    throw new Error(message(err))
  }
}

export async function getStudy(id) {
  try {
    return (await http.get(`/api/studies/${id}`)).data
  } catch (err) {
    throw new Error(err?.response?.status === 404 ? 'Study not found.' : message(err))
  }
}

export async function deleteStudy(id) {
  await http.delete(`/api/studies/${id}`)
}
