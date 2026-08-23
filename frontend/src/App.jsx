import { useState } from 'react'
import VoiceRecorder from './components/VoiceRecorder'
import ResultPanel from './components/ResultPanel'
import { uploadAudio } from './api/meeting'
import './App.css'

export default function App() {
  // status: 'idle' | 'uploading' | 'done' | 'error'
  const [uploadState, setUploadState] = useState({ status: 'idle', filename: null, error: null })

  async function handleAudioReady(blob) {
    setUploadState({ status: 'uploading', filename: null, error: null })
    try {
      const data = await uploadAudio(blob)
      setUploadState({ status: 'done', filename: data.filename, error: null })
    } catch (err) {
      const msg = err?.response?.data?.detail ?? err.message ?? '上传失败，请重试'
      setUploadState({ status: 'error', filename: null, error: msg })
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
        <ResultPanel uploadState={uploadState} />
      </main>
    </div>
  )
}
