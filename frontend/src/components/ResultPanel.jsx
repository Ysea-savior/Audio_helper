import './ResultPanel.css'

const DEMO_TRANSCRIPT =
  '我在杭州东站，朋友在西湖龙翔桥地铁站，帮我们找个中间的咖啡店'

const DEMO_PLACES = [
  { name: '星巴克（万象城店）', address: '上城区天目山路 398 号万象城 B1', distance: '2.3 km' },
  { name: 'Seesaw Coffee', address: '上城区湖滨路 22 号', distance: '2.6 km' },
  { name: "皮爷咖啡 Peet's", address: '上城区延安路 180 号银泰百货 3F', distance: '2.8 km' },
]

export default function ResultPanel() {
  return (
    <div className="result-panel">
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
