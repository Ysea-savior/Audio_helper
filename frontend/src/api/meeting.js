import axios from 'axios'

const client = axios.create({
  baseURL: 'http://localhost:8003',
  timeout: 30000,
})

/**
 * 上传录音文件到后端保存
 * @param {Blob} audioBlob
 * @returns {Promise<{ success: boolean, filename: string }>}
 */
export async function uploadAudio(audioBlob) {
  const form = new FormData()
  form.append('audio', audioBlob, 'recording.webm')

  const response = await client.post('/upload', form)
  return response.data
}

/**
 * 发送录音，走完整流水线，接收后端返回的音频 Blob（下一步实现）
 * @param {Blob} audioBlob
 * @returns {Promise<Blob>}
 */
export async function findMeetingPoint(audioBlob) {
  const form = new FormData()
  form.append('audio', audioBlob, 'recording.webm')

  const response = await client.post('/api/v1/find-meeting-point', form, {
    responseType: 'blob',
  })
  return response.data
}
