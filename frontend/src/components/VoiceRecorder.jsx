import './VoiceRecorder.css'

export default function VoiceRecorder() {
  function handleClick() {
    alert('录音功能下一步实现')
  }

  return (
    <div className="recorder-wrapper">
      <button className="mic-btn" onClick={handleClick} aria-label="开始录音">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
          strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="9" y="2" width="6" height="12" rx="3" />
          <path d="M5 10a7 7 0 0 0 14 0" />
          <line x1="12" y1="19" x2="12" y2="22" />
          <line x1="8" y1="22" x2="16" y2="22" />
        </svg>
      </button>
      <p className="recorder-hint">按下按钮，说出你们的位置</p>
    </div>
  )
}
