import './ResultPanel.css'

const DEMO_TRANSCRIPT =
  '我在杭州东站，朋友在西湖龙翔桥地铁站，帮我们找个中间的咖啡店'

const DEMO_PLACES = [
  { name: '星巴克（万象城店）', address: '上城区天目山路 398 号万象城 B1', distance: '2.3 km' },
  { name: 'Seesaw Coffee', address: '上城区湖滨路 22 号', distance: '2.6 km' },
  { name: "皮爷咖啡 Peet's", address: '上城区延安路 180 号银泰百货 3F', distance: '2.8 km' },
]

function UploadStatus({ uploadState }) {
  const { status, filename, error } = uploadState
  if (status === 'idle') return null

  return (
    <section className="upload-status-section">
      {status === 'uploading' && (
        <div className="upload-status upload-status--loading">
          <span className="upload-spinner" />
          正在上传音频…
        </div>
      )}
      {status === 'done' && (
        <div className="upload-status upload-status--success">
          <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
            <path fillRule="evenodd" d="M16.707 5.293a1 1 0 00-1.414 0L8 12.586 4.707 9.293a1 1 0 00-1.414 1.414l4 4a1 1 0 001.414 0l8-8a1 1 0 000-1.414z" clipRule="evenodd" />
          </svg>
          <span>上传成功：<code>{filename}</code></span>
        </div>
      )}
      {status === 'error' && (
        <div className="upload-status upload-status--error">
          <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
            <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-13a1 1 0 10-2 0v4a1 1 0 002 0V5zm-1 8a1 1 0 100 2 1 1 0 000-2z" clipRule="evenodd" />
          </svg>
          {error}
        </div>
      )}
    </section>
  )
}

export default function ResultPanel({ uploadState = { status: 'idle' } }) {
  return (
    <div className="result-panel">
      <UploadStatus uploadState={uploadState} />

      <section className="transcript-section">
        <h2 className="section-title">识别结果</h2>
        <p className="transcript-text">{DEMO_TRANSCRIPT}</p>
      </section>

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
