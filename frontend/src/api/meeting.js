import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

/**
 * 发送录音文件，接收后端返回的音频 Blob
 * @param {Blob} audioBlob - MediaRecorder 录制的音频
 * @returns {Promise<{ audioBlob: Blob, transcript: string, places: Array }>}
 */
export async function findMeetingPoint(audioBlob) {
  const form = new FormData()
  form.append('audio', audioBlob, 'recording.webm')

  const response = await client.post('/v1/find-meeting-point', form, {
    responseType: 'blob',
    headers: { 'Content-Type': 'multipart/form-data' },
  })

  return response.data
}
