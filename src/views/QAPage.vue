<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { qaApi } from '../api'
import type { QASession, QAMessage } from '../api'
import { ElMessage } from 'element-plus'
import { VideoPlay, User, Monitor } from '@element-plus/icons-vue'

const route = useRoute()
const sessionId = ref<number | null>(null)
const session = ref<QASession | null>(null)
const input = ref('')
const loading = ref(false)
const chatContainer = ref<HTMLElement | null>(null)

// If task_id and account_no are passed in query, create new session
const initSession = async () => {
  const taskId = route.query.task_id ? Number(route.query.task_id) : undefined
  const accountNo = route.query.account_no as string | undefined
  
  if (!sessionId.value && (taskId || accountNo)) {
    try {
      const res = await qaApi.createSession({
        task_id: taskId,
        account_no: accountNo,
        title: `Analysis: ${accountNo || 'Task ' + taskId}`
      })
      sessionId.value = res.data.id
      session.value = res.data
    } catch (e) {
      ElMessage.error('Failed to init session')
    }
  } else if (route.query.session_id) {
    sessionId.value = Number(route.query.session_id)
    loadSession()
  }
}

const loadSession = async () => {
  if (!sessionId.value) return
  try {
    const res = await qaApi.getSession(sessionId.value)
    session.value = res.data
    scrollToBottom()
  } catch (e) {
    ElMessage.error('Failed to load session')
  }
}

const scrollToBottom = () => {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight
    }
  })
}

const sendMessage = async () => {
  if (!input.value.trim() || !sessionId.value) return
  
  const query = input.value
  input.value = ''
  loading.value = true
  
  // Optimistic update
  if (session.value) {
    session.value.messages.push({
      id: -1,
      role: 'user',
      content: query,
      created_at: new Date().toISOString()
    })
    scrollToBottom()
  }
  
  try {
    const res = await qaApi.ask(sessionId.value, query)
    if (session.value) {
      session.value.messages.push(res.data)
      scrollToBottom()
    }
  } catch (e) {
    ElMessage.error('Failed to get answer')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  initSession()
})
</script>

<template>
  <div class="h-[calc(100vh-100px)] flex flex-col bg-white rounded-lg shadow">
    <!-- Header -->
    <div class="p-4 border-b flex justify-between items-center">
      <h2 class="text-lg font-medium">
        智能问答核查 
        <span v-if="session?.title" class="text-sm text-gray-500 ml-2">({{ session.title }})</span>
      </h2>
    </div>

    <!-- Chat Area -->
    <div ref="chatContainer" class="flex-1 overflow-y-auto p-4 space-y-6 bg-gray-50">
      <div v-for="msg in session?.messages" :key="msg.id" 
        class="flex" 
        :class="msg.role === 'user' ? 'justify-end' : 'justify-start'"
      >
        <div class="max-w-[80%] flex gap-3" :class="msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'">
          <!-- Avatar -->
          <div class="w-8 h-8 rounded-full flex items-center justify-center shrink-0"
            :class="msg.role === 'user' ? 'bg-blue-500 text-white' : 'bg-green-600 text-white'"
          >
            <el-icon v-if="msg.role === 'user'"><User /></el-icon>
            <el-icon v-else><Monitor /></el-icon>
          </div>
          
          <!-- Content -->
          <div class="space-y-1">
            <div class="p-3 rounded-lg shadow-sm whitespace-pre-wrap leading-relaxed"
              :class="msg.role === 'user' ? 'bg-blue-500 text-white' : 'bg-white text-gray-800'"
            >
              {{ msg.content }}
            </div>
            
            <!-- Reasoning Steps (for AI) -->
            <div v-if="msg.role === 'ai' && msg.meta_info?.steps" class="text-xs text-gray-400 mt-1 pl-1">
              <el-collapse accordion>
                <el-collapse-item title="Reasoning Process" name="1">
                  <div v-for="(step, idx) in msg.meta_info.steps" :key="idx" class="mb-2 p-2 bg-gray-100 rounded">
                    <div class="font-bold text-gray-600">{{ step.type }}: {{ step.tool }}</div>
                    <div class="truncate text-gray-500">{{ step.input }}</div>
                    <div v-if="step.output" class="mt-1 text-gray-700 bg-gray-200 p-1 rounded overflow-x-auto text-xs font-mono">
                      {{ step.output.substring(0, 200) }}...
                    </div>
                  </div>
                </el-collapse-item>
              </el-collapse>
            </div>
          </div>
        </div>
      </div>
      
      <!-- Loading State -->
      <div v-if="loading" class="flex justify-start">
         <div class="flex gap-3">
            <div class="w-8 h-8 rounded-full bg-green-600 text-white flex items-center justify-center">
              <el-icon class="is-loading"><Monitor /></el-icon>
            </div>
            <div class="bg-white p-3 rounded-lg text-gray-500 shadow-sm">
              正在思考并查询数据库...
            </div>
         </div>
      </div>
    </div>

    <!-- Input Area -->
    <div class="p-4 border-t bg-white">
      <div class="flex gap-2">
        <el-input 
          v-model="input" 
          placeholder="请输入关于交易的问题 (例如：谁是最大的交易对手？)" 
          @keyup.enter="sendMessage"
          :disabled="loading"
        />
        <el-button type="primary" @click="sendMessage" :loading="loading" :icon="VideoPlay">
          发送
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
:deep(.el-collapse-item__header) {
  height: 24px;
  line-height: 24px;
  font-size: 12px;
  color: #909399;
  border: none;
  background: transparent;
}
:deep(.el-collapse-item__wrap) {
  background: transparent;
  border: none;
}
</style>
