import './ResultPanel.css'

const DEMO_PLACES = [
  { name: '星巴克（万象城店）', address: '上城区天目山路 398 号万象城 B1', distance: '2.3 km' },
  { name: 'Seesaw Coffee', address: '上城区湖滨路 22 号', distance: '2.6 km' },
  { name: "皮爷咖啡 Peet's", address: '上城区延安路 180 号银泰百货 3F', distance: '2.8 km' },
]

const PHASE_LABELS = {
  uploading: '正在上传音频…',
  recognizing: '正在识别语音…',
  extracting: '正在提取地点信息…',
}

function StatusBar({ state }) {
  const { phase, filename, error } = state
  if (phase === 'idle') return null

  if (phase in PHASE_LABELS) {
    return (
      <section className="upload-status-section">
        <div className="upload-status upload-status--loading">
          <span className="upload-spinner" />
          {PHASE_LABELS[phase]}
        </div>
      </section>
    )
  }

  if (phase === 'done') {
    return (
      <section className="upload-status-section">
        <div className="upload-status upload-status--success">
          <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
            <path fillRule="evenodd" d="M16.707 5.293a1 1 0 00-1.414 0L8 12.586 4.707 9.293a1 1 0 00-1.414 1.414l4 4a1 1 0 001.414 0l8-8a1 1 0 000-1.414z" clipRule="evenodd" />
          </svg>
          <span>提取完成 &nbsp;·&nbsp; <code>{filename}</code></span>
        </div>
      </section>
    )
  }

  if (phase === 'error') {
    return (
      <section className="upload-status-section">
        <div className="upload-status upload-status--error">
          <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
            <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-13a1 1 0 10-2 0v4a1 1 0 002 0V5zm-1 8a1 1 0 100 2 1 1 0 000-2z" clipRule="evenodd" />
          </svg>
          {error}
        </div>
      </section>
    )
  }

  return null
}

function ExtractionCard({ extraction }) {
  if (!extraction) return null
  return (
    <section className="extraction-section">
      <h2 className="section-title">提取结果</h2>
      <ul className="extraction-list">
        <li className="extraction-item">
          <span className="extraction-label">我的位置</span>
          <span className="extraction-value">{extraction.address_a}</span>
        </li>
        <li className="extraction-item">
          <span className="extraction-label">朋友位置</span>
          <span className="extraction-value">{extraction.address_b}</span>
        </li>
        <li className="extraction-item">
          <span className="extraction-label">碰面目的</span>
          <span className="extraction-value extraction-value--tag">{extraction.category}</span>
        </li>
      </ul>
    </section>
  )
}

export default function ResultPanel({ state = { phase: 'idle' } }) {
  const { phase, transcript, extraction } = state
  const isProcessing = phase in PHASE_LABELS
  const showTranscript = transcript != null
  const showPlaceholder = phase === 'idle'

  return (
    <div className="result-panel">
      <StatusBar state={state} />

      <section className="transcript-section">
        <h2 className="section-title">识别结果</h2>
        {isProcessing && !transcript && (
          <p className="transcript-text transcript-text--muted">识别中，请稍候…</p>
        )}
        {showTranscript && (
          <p className="transcript-text">{transcript}</p>
        )}
        {showPlaceholder && (
          <p className="transcript-text transcript-text--muted">
            按住麦克风按钮开始录音，识别结果显示在这里
          </p>
        )}
      </section>

      <ExtractionCard extraction={extraction} />

      <section className="places-section">
        <h2 className="section-title">推荐碰面地点</h2>
        <ul className="place-list">
          {DEMO_PLACES.map((place, i) => (
            <li key={i} className="place-item">
              <div className="place-index">{i + 1}</div>
              <div className="place-info">
                <span className="place-name">{place.name}</span>
                <span className="place-address">{place.address}</span>
              </div>
              <span className="place-distance">{place.distance}</span>
            </li>
          ))}
        </ul>
      </section>

      <button className="play-btn" onClick={() => alert('播放功能下一步实现')}>
        <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <polygon points="5,3 19,12 5,21" />
        </svg>
        播放语音推荐
      </button>
    </div>
  )
}
