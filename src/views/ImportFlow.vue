<template>
  <div class="flex flex-col h-full bg-gray-50">
    <!-- Horizontal Stepper -->
    <div class="bg-white border-b px-12 py-6 mb-4 flex justify-center">
      <div class="flex items-center space-x-8 max-w-4xl w-full">
        <template v-for="(step, index) in steps" :key="index">
          <!-- Step Item -->
          <div 
            class="flex items-center gap-3 px-6 py-2 rounded-full transition-all duration-300"
            :class="currentStep === index + 1 ? 'bg-blue-600 text-white shadow-md transform scale-105' : 'text-gray-500 hover:bg-gray-100'"
          >
             <div 
               class="w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold border-2"
               :class="currentStep === index + 1 ? 'bg-white text-blue-600 border-white' : 'border-gray-300'"
             >
               {{ index + 1 }}
             </div>
             <div class="flex flex-col">
               <span class="font-bold text-base">{{ step.title }}</span>
               <span class="text-xs opacity-80" v-if="currentStep === index + 1">{{ step.desc }}</span>
             </div>
          </div>
          
          <!-- Arrow (except last) -->
          <div v-if="index < steps.length - 1" class="flex-1 flex justify-center text-gray-300">
             <el-icon :size="20"><ArrowRight /></el-icon>
          </div>
        </template>
      </div>
    </div>

    <!-- Main Content -->
    <div class="flex-1 px-8 pb-8 overflow-auto flex justify-center">
      <div class="bg-white rounded-xl shadow-sm border border-gray-100 min-h-[600px] p-8 w-full max-w-5xl">
        <h2 class="text-2xl font-bold text-gray-800 mb-6 border-b pb-4">{{ steps[currentStep - 1].title }}</h2>
        
        <!-- Step 1: Upload -->
        <div v-if="currentStep === 1">
          <el-form label-position="top" class="max-w-3xl">
            <el-form-item label="选择银行/平台模板">
              <div class="flex gap-2 w-full">
                <el-select v-model="selectedTemplate" placeholder="请选择模板" class="flex-1">
                  <el-option
                    v-for="item in templates"
                    :key="item.id"
                    :label="item.name"
                    :value="item.id"
                  />
                </el-select>
                <el-button type="primary" @click="showCreateTemplateDialog = true">
                  <el-icon class="mr-1"><Plus /></el-icon> 新建模板
                </el-button>
                <el-button 
                  type="danger" 
                  plain 
                  :disabled="!selectedTemplate" 
                  @click="handleDeleteTemplate"
                  :loading="deletingTemplate"
                >
                  <el-icon><Delete /></el-icon> 删除
                </el-button>
              </div>
            </el-form-item>
            
            <el-form-item label="上传流水文件 (Excel)">
              <el-upload
                class="upload-demo w-full"
                drag
                action=""
                :http-request="handleUpload"
                :show-file-list="false"
                accept=".xlsx,.xls"
              >
                <el-icon class="el-icon--upload"><upload-filled /></el-icon>
                <div class="el-upload__text">
                  Drop file here or <em>click to upload</em>
                </div>
                <template #tip>
                  <div class="el-upload__tip">
                    支持 .xlsx, .xls 文件，大小不超过 50MB
                  </div>
                </template>
              </el-upload>
            </el-form-item>

            <div v-if="uploadStatus === 'uploading'" class="mt-4">
              <el-progress :percentage="50" indeterminate />
              <p class="text-sm text-gray-500 mt-2">正在上传并解析文件...</p>
            </div>
          </el-form>
        </div>

        <!-- Step 2: Validation Preview -->
        <div v-if="currentStep === 2">
          <div class="flex gap-4 mb-4">
             <el-statistic title="总行数" :value="previewData?.total_count" />
             <el-statistic title="有效行" :value="previewData?.valid_count" value-style="color: green" />
             <el-statistic title="错误行" :value="previewData?.error_count" value-style="color: red" />
             <el-statistic title="重复行" :value="previewData?.duplicate_count" value-style="color: orange" />
          </div>

          <el-tabs v-model="activeTab">
            <el-tab-pane label="错误明细" name="errors">
              <el-table :data="previewData?.error_logs" style="width: 100%" height="400">
                <el-table-column prop="row_index" label="行号" width="80" />
                <el-table-column prop="message" label="错误信息" />
                <el-table-column label="原始数据">
                   <template #default="scope">
                     <pre class="text-xs">{{ JSON.stringify(scope.row.raw_data, null, 2) }}</pre>
                   </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            <el-tab-pane label="重复数据" name="duplicates">
               <el-table :data="previewData?.duplicate_logs" style="width: 100%" height="400">
                <el-table-column prop="row_index" label="行号" width="80" />
                <el-table-column prop="message" label="信息" />
                <el-table-column label="原始数据">
                   <template #default="scope">
                     <pre class="text-xs">{{ JSON.stringify(scope.row.raw_data, null, 2) }}</pre>
                   </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            <el-tab-pane label="有效数据预览" name="valid">
               <el-table :data="previewData?.valid_rows" style="width: 100%" height="400">
                <el-table-column prop="account_no" label="账号" width="180" />
                <el-table-column prop="trans_time" label="交易时间" width="180" />
                <el-table-column prop="amount" label="金额" />
                <el-table-column prop="loan_flag" label="借贷" />
                <el-table-column prop="opponent_account_name" label="对手户名" />
              </el-table>
            </el-tab-pane>
          </el-tabs>

          <div class="mt-6 flex justify-end gap-4">
            <el-button @click="currentStep = 1">重新上传</el-button>
            <el-button type="primary" @click="handleCommit" :loading="committing">确认入库</el-button>
          </div>
        </div>

        <!-- Step 3: Result -->
        <div v-if="currentStep === 3" class="text-center py-12">
           <el-result
            icon="success"
            title="入库成功"
            :sub-title="commitMessage"
          >
            <template #extra>
              <el-button type="primary" @click="resetFlow">继续导入</el-button>
              <el-button @click="$router.push({ path: '/tasks', query: { batch_id: batchId } })">查看报告</el-button>
            </template>
          </el-result>
        </div>

      </div>
    </div>

    <!-- Create Template Dialog -->
    <el-dialog v-model="showCreateTemplateDialog" title="新建导入模板" width="500px">
      <el-form :model="templateForm" label-width="100px">
        <el-form-item label="银行名称" required>
          <el-input v-model="templateForm.name" placeholder="例如：中国银行个人流水" />
        </el-form-item>
        <el-form-item label="模板表头" required>
          <el-input 
            v-model="templateForm.headers" 
            type="textarea" 
            :rows="3"
            placeholder="请输入Excel表头，用顿号(、)隔开。例如：交易日期、借贷标志、金额、余额..." 
          />
          <div class="text-xs text-gray-500 mt-1">
            请按顺序输入Excel中的列名。系统将尝试自动匹配标准字段。
            <br>标准字段包括：交易时间, 借贷标志, 金额, 余额, 对方账号, 对方户名, 摘要, 交易币种
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showCreateTemplateDialog = false">取消</el-button>
          <el-button type="primary" @click="handleCreateTemplate" :loading="creatingTemplate">
            创建
          </el-button>
        </span>
      </template>
    </el-dialog>

  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { UploadFilled, Plus, Delete, ArrowRight } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api, { importApi } from '../api'

const steps = [
  { title: '上传与模板', desc: '选择模板并上传文件' },
  { title: '校验预览', desc: '查看数据校验结果' },
  { title: '确认入库', desc: '完成数据导入' },
]

const currentStep = ref(1)
const templates = ref<any[]>([])
const selectedTemplate = ref<number | null>(null)
const batchId = ref<number | null>(null)
const uploadStatus = ref('')
const previewData = ref<any>(null)
const activeTab = ref('errors')
const committing = ref(false)
const commitMessage = ref('')

// Template Creation
const showCreateTemplateDialog = ref(false)
const creatingTemplate = ref(false)
const deletingTemplate = ref(false)
const templateForm = ref({
  name: '',
  headers: ''
})

const fetchTemplates = async () => {
  try {
    const res = await api.get('/import/templates')
    templates.value = res.data
  } catch (error) {
    ElMessage.error('获取模板失败')
  }
}

onMounted(() => {
  fetchTemplates()
})

const handleDeleteTemplate = async () => {
  if (!selectedTemplate.value) return
  
  try {
    await ElMessageBox.confirm(
      '确定要删除该模板吗？此操作无法撤销。',
      '警告',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    deletingTemplate.value = true
    await importApi.deleteTemplate(selectedTemplate.value)
    ElMessage.success('模板删除成功')
    selectedTemplate.value = null
    await fetchTemplates()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  } finally {
    deletingTemplate.value = false
  }
}

const handleCreateTemplate = async () => {
  if (!templateForm.value.name || !templateForm.value.headers) {
    ElMessage.warning('请填写完整信息')
    return
  }
  
  creatingTemplate.value = true
  try {
    // Simple heuristic mapping based on headers
    // In a real app, user should map manually. 
    // Here we assume user inputs headers corresponding to what system expects or we try to map by name.
    
    // Support multiple delimiters: Chinese comma, English comma, spaces, newlines
    const headers = templateForm.value.headers
      .replace(/[，\s\n]+/g, '、') // Normalize separators
      .split('、')
      .map(h => h.trim())
      .filter(h => h) // Remove empty
      
    if (headers.length === 0) {
      ElMessage.warning('未检测到有效的表头，请检查输入')
      creatingTemplate.value = false
      return
    }

    const mapping: Record<string, string> = {}
    
    // Auto-map common names
    // System Standard Fields: account_no, trans_time, amount, loan_flag, opponent_account_no, opponent_name, summary, balance
    
    headers.forEach(h => {
       if (h.includes('交易时间') || h.includes('日期')) mapping['trans_time'] = h
       else if (h.includes('借贷') || h.includes('标志')) mapping['loan_flag'] = h
       else if (h.includes('金额') || h.includes('发生额')) mapping['amount'] = h
       else if (h.includes('余额')) mapping['balance'] = h
       else if (h.includes('对方账号') || h.includes('对手账号')) mapping['opponent_account_no'] = h
       else if (h.includes('对方户名') || h.includes('对手户名')) mapping['opponent_name'] = h
       else if (h.includes('摘要') || h.includes('用途')) mapping['summary'] = h
       else if (h.includes('账号') || h.includes('卡号')) mapping['account_no'] = h
    })
    
    // Validate required fields
    // Strict validation removed as per user request
    /*
    const requiredFields = {
      'account_no': '账号/卡号',
      'trans_time': '交易时间/日期',
      'amount': '金额',
      'loan_flag': '借贷标志'
    }
    
    const missingFields: string[] = []
    Object.entries(requiredFields).forEach(([key, label]) => {
      if (!mapping[key]) {
        missingFields.push(label)
      }
    })
    
    if (missingFields.length > 0) {
      ElMessage.error(`无法识别以下必填字段，请检查表头名称：${missingFields.join('、')}。请确保表头包含这些关键信息。`)
      creatingTemplate.value = false
      return
    }
    */

    await importApi.createTemplate({
      name: templateForm.value.name,
      template_json: {
        mapping: mapping,
        headers: headers
      }
    })
    
    ElMessage.success('模板创建成功')
    showCreateTemplateDialog.value = false
    templateForm.value = { name: '', headers: '' }
    
    // Refresh list and ensure reactivity
    // Use try-catch here so it doesn't block the UI if fetch fails
    try {
      await fetchTemplates()
    } catch (err) {
      console.error('Auto-refresh templates failed', err)
      // We don't show error to user here to avoid confusion ("Success" then "Error")
    }
    
  } catch (e: any) {
    console.error('Create template error:', e)
    const errorMsg = e.response?.data?.detail || '创建失败，请检查网络或重试'
    ElMessage.error(errorMsg)
  } finally {
    creatingTemplate.value = false
  }
}

const handleUpload = async (options: any) => {
  if (!selectedTemplate.value) {
    ElMessage.warning('请先选择模板')
    return
  }

  uploadStatus.value = 'uploading'
  const formData = new FormData()
  formData.append('file', options.file)

  try {
    // 1. Upload
    const uploadRes = await api.post('/import/upload', formData)
    batchId.value = uploadRes.data.id
    
    // 2. Validate
    const validateFormData = new FormData()
    validateFormData.append('batch_id', batchId.value.toString())
    validateFormData.append('template_id', selectedTemplate.value.toString())
    
    const validateRes = await api.post('/import/validate', validateFormData)
    previewData.value = validateRes.data
    
    currentStep.value = 2
    uploadStatus.value = 'done'
    
    if (previewData.value.error_count > 0 || previewData.value.duplicate_count > 0) {
      ElMessage.warning('存在校验错误或重复数据，请检查')
    } else {
      ElMessage.success('校验通过')
      activeTab.value = 'valid'
    }
    
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '上传/校验失败')
    uploadStatus.value = 'error'
  }
}

const handleCommit = async () => {
  if (!batchId.value || !selectedTemplate.value) return
  
  committing.value = true
  try {
    const formData = new FormData()
    formData.append('batch_id', batchId.value.toString())
    formData.append('template_id', selectedTemplate.value.toString())
    
    const res = await api.post('/import/commit', formData)
    commitMessage.value = res.data.message
    currentStep.value = 3
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '入库失败')
  } finally {
    committing.value = false
  }
}

const resetFlow = () => {
  currentStep.value = 1
  batchId.value = null
  previewData.value = null
  selectedTemplate.value = null
  activeTab.value = 'errors'
}
</script>
