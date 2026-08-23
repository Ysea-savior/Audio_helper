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
 * 发送录音到后端进行语音识别
 * @param {Blob} audioBlob
 * @returns {Promise<{ text: string }>}
 */
export async function recognizeSpeech(audioBlob) {
  const form = new FormData()
  form.append('audio', audioBlob, 'recording.webm')
  const response = await client.post('/asr', form)
  return response.data
}

/**
 * 提取识别文字中的地点和碰面目的
 * @param {string} text - ASR 识别出的文字
 * @returns {Promise<{ address_a: string, address_b: string, category: string }>}
 */
export async function extractInfo(text) {
  const response = await client.post('/extract', { text })
  return response.data
}

/**
 * 发送录音，走完整流水线，接收后端返回的音频 Blob（后续实现）
 * @param {Blob} audioBlob
 * @returns {Promise<Blob>}
 */
export async function findMeetingPoint(audioBlob) {
  const form = new FormData()
  form.append('audio', audioBlob, 'recording.webm')
  const response = await client.post('/v1/find-meeting-point', form, {
    responseType: 'blob',
  })
  return response.data
}
