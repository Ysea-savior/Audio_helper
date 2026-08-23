import { useState } from 'react'
import VoiceRecorder from './components/VoiceRecorder'
import ResultPanel from './components/ResultPanel'
import { uploadAudio, recognizeSpeech } from './api/meeting'
import './App.css'

const IDLE = { phase: 'idle', filename: null, transcript: null, error: null }

export default function App() {
  const [state, setState] = useState(IDLE)

  async function handleAudioReady(blob) {
    // 第一步：上传保存
    setState({ phase: 'uploading', filename: null, transcript: null, error: null })
    let filename
    try {
      const data = await uploadAudio(blob)
      filename = data.filename
    } catch (err) {
      const msg = err?.response?.data?.detail ?? err.message ?? '上传失败，请重试'
      setState({ phase: 'error', filename: null, transcript: null, error: msg })
      return
    }

    // 第二步：语音识别
    setState({ phase: 'recognizing', filename, transcript: null, error: null })
    try {
      const data = await recognizeSpeech(blob)
      setState({ phase: 'done', filename, transcript: data.text, error: null })
    } catch (err) {
      const msg = err?.response?.data?.detail ?? err.message ?? '语音识别失败，请重试'
      setState({ phase: 'error', filename, transcript: null, error: msg })
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">语音约碰面</h1>
        <p className="app-subtitle">说出你们的位置，找一个中间的地方</p>
      </header>

      <main className="app-main">
        <VoiceRecorder onAudioReady={handleAudioReady} />
        <ResultPanel state={state} />
      </main>
    </div>
  )
}
