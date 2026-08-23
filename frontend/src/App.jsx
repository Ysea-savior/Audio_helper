import VoiceRecorder from './components/VoiceRecorder'
import ResultPanel from './components/ResultPanel'
import './App.css'

export default function App() {
  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">语音约碰面</h1>
        <p className="app-subtitle">说出你们的位置，找一个中间的地方</p>
      </header>

      <main className="app-main">
        <VoiceRecorder />
        <ResultPanel />
      </main>
    </div>
  )
}
