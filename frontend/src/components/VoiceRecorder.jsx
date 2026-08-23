import { useState, useRef, useCallback } from 'react'
import './VoiceRecorder.css'

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatDuration(ms) {
  const s = Math.round(ms / 1000)
  const m = Math.floor(s / 60)
  const sec = s % 60
  return m > 0 ? `${m}:${String(sec).padStart(2, '0')}` : `${sec} 秒`
}

export default function VoiceRecorder({ onAudioReady }) {
  const [isRecording, setIsRecording] = useState(false)
  const [audioURL, setAudioURL] = useState(null)
  const [meta, setMeta] = useState(null) // { duration, size }
  const [error, setError] = useState(null)

  const recorderRef = useRef(null)
  const chunksRef = useRef([])
  const startTimeRef = useRef(null)
  // 防止 mouseup 和 touchend 同时触发
  const stoppedRef = useRef(false)

  const startRecording = useCallback(async () => {
    setError(null)
    setAudioURL(null)
    setMeta(null)
    stoppedRef.current = false

    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      setError('无法访问麦克风，请在浏览器授权后重试')
      return
    }

    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : 'audio/webm'

    const recorder = new MediaRecorder(stream, { mimeType })
    chunksRef.current = []

    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data)
    }

    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop())
      const duration = Date.now() - startTimeRef.current
      const blob = new Blob(chunksRef.current, { type: mimeType })
      const url = URL.createObjectURL(blob)

      setAudioURL(url)
      setMeta({ duration, size: blob.size })
      setIsRecording(false)
      onAudioReady?.(blob)
    }

    recorder.start()
    recorderRef.current = recorder
    startTimeRef.current = Date.now()
    setIsRecording(true)
  }, [onAudioReady])

  const stopRecording = useCallback(() => {
    if (stoppedRef.current) return
    stoppedRef.current = true
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    }
  }, [])

  return (
    <div className="recorder-wrapper">
      <button
        className={`mic-btn${isRecording ? ' mic-btn--recording' : ''}`}
        onMouseDown={startRecording}
        onMouseUp={stopRecording}
        onMouseLeave={isRecording ? stopRecording : undefined}
        onTouchStart={(e) => { e.preventDefault(); startRecording() }}
        onTouchEnd={(e) => { e.preventDefault(); stopRecording() }}
        aria-label={isRecording ? '录音中，松开停止' : '按住录音'}
      >
        {isRecording ? (
          <span className="recording-dot" aria-hidden="true" />
        ) : (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
            strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <rect x="9" y="2" width="6" height="12" rx="3" />
            <path d="M5 10a7 7 0 0 0 14 0" />
            <line x1="12" y1="19" x2="12" y2="22" />
            <line x1="8" y1="22" x2="16" y2="22" />
          </svg>
        )}
      </button>

      <p className="recorder-hint">
        {isRecording ? '录音中…松开停止' : '按住按钮，说出你们的位置'}
      </p>

      {error && <p className="recorder-error">{error}</p>}

      {meta && (
        <div className="audio-preview">
          <div className="audio-meta">
            <span>时长：{formatDuration(meta.duration)}</span>
            <span>大小：{formatSize(meta.size)}</span>
          </div>
          <audio className="audio-player" src={audioURL} controls />
        </div>
      )}
    </div>
  )
}
