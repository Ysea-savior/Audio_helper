import { useState } from 'react'
import VoiceRecorder from './components/VoiceRecorder'
import ResultPanel from './components/ResultPanel'
import { uploadAudio, recognizeSpeech, extractInfo } from './api/meeting'
import './App.css'

const IDLE = {
  phase: 'idle',
  filename: null,
  transcript: null,
  extraction: null,
  error: null,
}

function errMsg(err, fallback) {
  return err?.response?.data?.detail ?? err?.message ?? fallback
}

export default function App() {
  const [state, setState] = useState(IDLE)

  async function handleAudioReady(blob) {
    // 第一步：上传保存
    setState({ ...IDLE, phase: 'uploading' })
    let filename
    try {
      const data = await uploadAudio(blob)
      filename = data.filename
    } catch (err) {
      setState({ ...IDLE, phase: 'error', error: errMsg(err, '上传失败，请重试') })
      return
    }

    // 第二步：语音识别
    setState({ ...IDLE, phase: 'recognizing', filename })
    let transcript
    try {
      const data = await recognizeSpeech(blob)
      transcript = data.text
    } catch (err) {
      setState({ ...IDLE, phase: 'error', filename, error: errMsg(err, '语音识别失败，请重试') })
      return
    }

    // 第三步：信息提取
    setState({ ...IDLE, phase: 'extracting', filename, transcript })
    try {
      const extraction = await extractInfo(transcript)
      setState({ phase: 'done', filename, transcript, extraction, error: null })
    } catch (err) {
      setState({
        phase: 'error',
        filename,
        transcript,
        extraction: null,
        error: errMsg(err, '地点信息提取失败，请重试'),
      })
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
