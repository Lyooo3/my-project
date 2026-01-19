import axios from 'axios'

const api = axios.create({
  baseURL: 'http://localhost:8000/api',
  timeout: 15000, // 15 seconds timeout
})

export interface BankTemplate {
  id: number
  name: string
  mapping_rules: Record<string, string>
  created_at: string
}

export interface QASession {
  id: number
  title: string
  created_at: string
  messages: QAMessage[]
}

export interface QAMessage {
  id: number
  role: 'user' | 'ai' | 'system'
  content: string
  meta_info?: any
  created_at: string
}

export interface Report {
  id: number
  title: string
  task_id: number
  account_no?: string
  content_json: any
  file_path?: string
  created_at: string
}

export interface AuditLog {
  id: number
  action: string
  target_type: string
  target_id: string
  user_id: string
  details: any
  created_at: string
}

export const importApi = {
  getTemplates: () => api.get<BankTemplate[]>('/import/templates'),
  getBatches: () => api.get<any[]>('/import/batches'),
  createTemplate: (data: { name: string; template_json: any }) => 
    api.post<BankTemplate>('/import/templates', data),
    
  deleteBatch: (id: number) =>
    api.delete(`/import/batches/${id}`),

  deleteTemplate: (id: number) => 
    api.delete(`/import/templates/${id}`),
}

export const dataCenterApi = {
    getTransactions: (params: any) => api.get('/datacenter/transactions', { params })
}

export const qaApi = {
  createSession: (data: { task_id?: number; account_no?: string; title?: string }) => 
    api.post<QASession>('/qa/session', data),
    
  getSession: (id: number) => 
    api.get<QASession>(`/qa/session/${id}`),
    
  ask: (sessionId: number, query: string) => 
    api.post<QAMessage>('/qa/ask', { session_id: sessionId, query }),
}

export const reportApi = {
  generate: (data: { task_id: number; account_no?: string; title: string }) => 
    api.post<Report>('/reports/generate', data),
    
  get: (id: number) => 
    api.get<Report>(`/reports/${id}`),
    
  downloadUrl: (id: number) => 
    `http://localhost:8000/api/reports/${id}/download`,
}

export const auditApi = {
  getLogs: (skip = 0, limit = 50) => 
    api.get<AuditLog[]>('/audit/logs', { params: { skip, limit } }),
}

export default api
