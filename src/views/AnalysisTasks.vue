<template>
  <div class="p-8">
    <div class="flex justify-between items-center mb-6">
      <h1 class="text-2xl font-bold">研判任务管理</h1>
      <el-button type="primary" @click="dialogVisible = true">
        <el-icon class="mr-1"><Plus /></el-icon> 新建研判任务
      </el-button>
    </div>

    <!-- Task List -->
    <el-card shadow="never">
      <el-table :data="tasks" style="width: 100%" v-loading="loading">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" label="任务名称" />
        <el-table-column prop="batch_filename" label="来源批次" />
        <el-table-column prop="status" label="状态">
          <template #default="scope">
            <el-tag :type="getStatusType(scope.row.status)">{{ formatStatus(scope.row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" />
        <el-table-column label="操作" width="200">
          <template #default="scope">
            <el-button size="small" @click="viewResults(scope.row.id)" :disabled="scope.row.status !== 'COMPLETED'">查看结果</el-button>
            <el-button size="small" type="success" @click="exportResults(scope.row.id)" :disabled="scope.row.status !== 'COMPLETED'">导出</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Create Task Dialog -->
    <el-dialog v-model="dialogVisible" title="新建研判任务" width="500px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="任务名称">
          <el-input v-model="form.name" placeholder="请输入任务名称" />
        </el-form-item>
        <el-form-item label="选择批次">
          <!-- TODO: Load actual batches -->
          <el-select v-model="form.batch_id" placeholder="请选择导入批次">
            <el-option v-for="b in batches" :key="b.id" :label="`${b.id} - ${b.filename}`" :value="b.id" />
          </el-select>
        </el-form-item>
        <!-- Future: Config selection -->
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" @click="createTask" :loading="creating">开始研判</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- Results Drawer -->
    <el-drawer v-model="drawerVisible" title="研判结果详情" size="70%">
      <div v-loading="resultsLoading" class="p-4">
        <div class="flex justify-between mb-4">
            <span>共找到 {{ totalResults }} 个符合特征的账号</span>
            <el-button type="success" link @click="exportResults(currentTaskId)">导出Excel</el-button>
        </div>
        
        <el-table :data="results" style="width: 100%" height="calc(100vh - 200px)">
          <el-table-column prop="account_no" label="账号" width="180" />
          <el-table-column prop="total_score" label="总分" sortable width="100">
             <template #default="scope">
                <span class="font-bold text-red-500">{{ scope.row.total_score }}</span>
             </template>
          </el-table-column>
          <el-table-column label="命中特征">
            <template #default="scope">
               <div class="flex flex-wrap gap-1">
                 <el-tag v-for="tag in scope.row.feature_tags" :key="tag" size="small" type="danger" effect="plain">{{ tag }}</el-tag>
               </div>
            </template>
          </el-table-column>
          <el-table-column prop="hit_summary" label="摘要" show-overflow-tooltip />
          <el-table-column type="expand">
             <template #default="props">
                <div class="p-4 bg-gray-50">
                    <h4 class="mb-2 font-bold">特征命中明细:</h4>
                    <el-table :data="props.row.feature_hits" size="small" border>
                        <el-table-column prop="feature_name" label="特征名" width="150" />
                        <el-table-column prop="severity" label="等级" width="100">
                            <template #default="scope">
                                <el-tag :type="scope.row.severity === 'HIGH' ? 'danger' : 'info'">{{ scope.row.severity }}</el-tag>
                            </template>
                        </el-table-column>
                        <el-table-column prop="hit_reason" label="命中原因" />
                        <el-table-column prop="score" label="得分" width="80" />
                    </el-table>
                </div>
             </template>
          </el-table-column>
        </el-table>
        
        <div class="mt-4 flex justify-end">
            <el-pagination 
               layout="prev, pager, next" 
               :total="totalResults" 
               v-model:current-page="currentPage"
               @current-change="loadResults"
            />
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'
import api, { importApi } from '../api'

const route = useRoute()
const tasks = ref([])
const loading = ref(false)
const dialogVisible = ref(false)
const creating = ref(false)
const form = ref({ name: '', batch_id: null })
const batches = ref<any[]>([]) 

const drawerVisible = ref(false)
const resultsLoading = ref(false)
const results = ref([])
const totalResults = ref(0)
const currentPage = ref(1)
const currentTaskId = ref<number | null>(null)

onMounted(async () => {
  await loadTasks()
  await loadBatches()
  
  // Check for query param
  if (route.query.batch_id) {
      const bid = Number(route.query.batch_id)
      if (!isNaN(bid)) {
          form.value.batch_id = bid
          // Auto fill name
          const b = batches.value.find(x => x.id === bid)
          if (b) {
              form.value.name = `分析任务 - ${b.batch_name || b.filename}`
          }
          dialogVisible.value = true
      }
  }
})

const loadTasks = async () => {
  loading.value = true
  try {
    const res = await api.get('/tasks/')
    tasks.value = res.data
  } catch (e) {
    ElMessage.error('加载任务失败')
  } finally {
    loading.value = false
  }
}

const loadBatches = async () => {
    try {
        const res = await importApi.getBatches()
        batches.value = res.data
    } catch {
        // Fallback or empty
    }
}

const createTask = async () => {
  if (!form.value.name || !form.value.batch_id) {
    ElMessage.warning('请填写完整')
    return
  }
  creating.value = true
  try {
    await api.post('/tasks/', null, { params: form.value })
    ElMessage.success('任务已创建并开始运行')
    dialogVisible.value = false
    loadTasks()
  } catch (e) {
    ElMessage.error('创建失败')
  } finally {
    creating.value = false
  }
}

const viewResults = (taskId: number) => {
    currentTaskId.value = taskId
    drawerVisible.value = true
    currentPage.value = 1
    loadResults()
}

const loadResults = async () => {
    if (!currentTaskId.value) return
    resultsLoading.value = true
    try {
        const res = await api.get(`/tasks/${currentTaskId.value}/results`, {
            params: { page: currentPage.value }
        })
        results.value = res.data.items
        totalResults.value = res.data.total
    } catch (e) {
        ElMessage.error('加载结果失败')
    } finally {
        resultsLoading.value = false
    }
}

const exportResults = (taskId: number) => {
    window.open(`http://localhost:8000/api/tasks/${taskId}/export`)
}

const getStatusType = (status: string) => {
  switch (status) {
    case 'COMPLETED': return 'success'
    case 'RUNNING': return 'primary'
    case 'FAILED': return 'danger'
    default: return 'info'
  }
}

const formatStatus = (status: string) => {
    switch (status) {
        case 'PENDING': return '等待中'
        case 'RUNNING': return '进行中'
        case 'COMPLETED': return '已完成'
        case 'FAILED': return '失败'
        default: return status
    }
}
</script>
