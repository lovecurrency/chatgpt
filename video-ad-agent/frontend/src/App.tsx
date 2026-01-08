import { useState, useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'motion/react'
import {
  Film,
  Sparkles,
  Palette,
  Crown,
  Zap,
  Clock,
  Download,
  RefreshCw,
  AlertCircle,
  CheckCircle,
  Search,
  FileText,
  Video,
  Scissors,
  Star,
  Clapperboard,
  BookOpen,
  Baby,
  Flame
} from 'lucide-react'
import './App.css'

// Types
type Mode = 'brand' | 'prompt' | 'animation'
type Style = 'luxury' | 'modern' | 'heritage' | 'playful'
type Category = 'story' | 'mythological' | 'kids'
type AppState = 'form' | 'processing' | 'complete' | 'error'

interface JobStatus {
  job_id: string
  status: 'queued' | 'processing' | 'completed' | 'failed'
  stage: string
  progress: number
  message: string
  video_url: string | null
  error: string | null
}

// API Configuration - uses Vite proxy in development
const API_BASE = ''

// Pipeline stages for visualization
const PIPELINE_STAGES = [
  { id: 'RESEARCH', label: 'Research', icon: Search },
  { id: 'SCRIPT', label: 'Script', icon: FileText },
  { id: 'GENERATE', label: 'Generate', icon: Video },
  { id: 'EDIT', label: 'Edit', icon: Scissors },
  { id: 'EVALUATE', label: 'Evaluate', icon: Star },
]

// Style options
const STYLE_OPTIONS: { value: Style; label: string; icon: string }[] = [
  { value: 'luxury', label: 'Luxury', icon: '✨' },
  { value: 'modern', label: 'Modern', icon: '⚡' },
  { value: 'heritage', label: 'Heritage', icon: '🏛️' },
  { value: 'playful', label: 'Playful', icon: '🎨' },
]

// Category options for animation mode
const CATEGORY_OPTIONS: { value: Category; label: string; description: string; icon: React.ReactNode }[] = [
  { value: 'story', label: 'Story', description: 'Original animated stories', icon: <BookOpen size={24} /> },
  { value: 'mythological', label: 'Mythological', description: 'Epic tales & legends', icon: <Flame size={24} /> },
  { value: 'kids', label: 'Kids', description: 'Fun for children', icon: <Baby size={24} /> },
]

function App() {
  // App state
  const [appState, setAppState] = useState<AppState>('form')
  const [selectedMode, setSelectedMode] = useState<Mode>('prompt')

  // Form state
  const [brandName, setBrandName] = useState('')
  const [prompt, setPrompt] = useState('')
  const [topic, setTopic] = useState('')
  const [style, setStyle] = useState<Style>('luxury')
  const [category, setCategory] = useState<Category>('story')
  const [duration, setDuration] = useState(30)
  const [skipEvaluation, setSkipEvaluation] = useState(false)

  // Job state
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Video player ref
  const videoRef = useRef<HTMLVideoElement>(null)

  // Poll job status
  useEffect(() => {
    if (!jobId || appState !== 'processing') return

    const pollInterval = setInterval(async () => {
      try {
        const response = await fetch(`${API_BASE}/api/jobs/${jobId}`)
        const data: JobStatus = await response.json()
        setJobStatus(data)

        if (data.status === 'completed') {
          setAppState('complete')
          clearInterval(pollInterval)
        } else if (data.status === 'failed') {
          setError(data.error || 'Video generation failed')
          setAppState('error')
          clearInterval(pollInterval)
        }
      } catch (err) {
        console.error('Failed to poll job status:', err)
      }
    }, 2000)

    return () => clearInterval(pollInterval)
  }, [jobId, appState])

  // Submit handler
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    let endpoint = ''
    let body: Record<string, unknown> = {}

    if (selectedMode === 'brand') {
      if (!brandName.trim()) {
        setError('Please enter a brand name')
        return
      }
      endpoint = '/api/generate/brand'
      body = {
        brand_name: brandName,
        duration,
        style,
        skip_evaluation: skipEvaluation,
      }
    } else if (selectedMode === 'prompt') {
      if (!prompt.trim()) {
        setError('Please enter a video concept')
        return
      }
      endpoint = '/api/generate/prompt'
      body = {
        prompt,
        topic: topic || undefined,
        duration,
        style,
        skip_evaluation: skipEvaluation,
      }
    } else {
      if (!prompt.trim()) {
        setError('Please enter an animation concept')
        return
      }
      endpoint = '/api/generate/animation'
      body = {
        prompt,
        category,
        duration,
        style,
        skip_evaluation: skipEvaluation,
      }
    }

    try {
      const response = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })

      if (!response.ok) {
        throw new Error('Failed to start video generation')
      }

      const data = await response.json()
      setJobId(data.job_id)
      setAppState('processing')
      setJobStatus({
        job_id: data.job_id,
        status: 'queued',
        stage: 'INIT',
        progress: 0,
        message: 'Starting video generation...',
        video_url: null,
        error: null,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred')
      setAppState('error')
    }
  }

  // Reset handler
  const handleReset = () => {
    setAppState('form')
    setJobId(null)
    setJobStatus(null)
    setError(null)
  }

  // Get current stage index for pipeline visualization
  const getCurrentStageIndex = () => {
    if (!jobStatus) return -1
    const stageMap: Record<string, number> = {
      INIT: -1,
      RESEARCH: 0,
      ENHANCE: 0,
      ANIMATE: 0,
      SCRIPT: 1,
      GENERATE: 2,
      EDIT: 3,
      EVALUATE: 4,
      COMPLETE: 5,
    }
    return stageMap[jobStatus.stage] ?? -1
  }

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <div className="header-content">
          <div className="logo-section">
            <motion.div
              className="logo-icon"
              whileHover={{ scale: 1.05, rotate: 5 }}
              whileTap={{ scale: 0.95 }}
            >
              <Clapperboard size={28} />
            </motion.div>
            <div className="logo-text">
              <h1>VideoForge AI</h1>
              <span>Cinematic Video Generation</span>
            </div>
          </div>
          <div className="header-badge">
            <span className="pulse-dot" />
            Powered by Veo 2 & Gemini
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <AnimatePresence mode="wait">
        {appState === 'form' && (
          <motion.section
            className="hero"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
          >
            <h2>
              <span>Create Stunning</span>
              <span className="highlight">Video Advertisements</span>
            </h2>
            <p className="hero-subtitle">
              Transform your ideas into professional video ads using cutting-edge AI.
              Choose your mode, describe your vision, and watch the magic unfold.
            </p>
          </motion.section>
        )}
      </AnimatePresence>

      {/* Mode Selector */}
      <AnimatePresence mode="wait">
        {appState === 'form' && (
          <motion.section
            className="mode-selector"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ delay: 0.1 }}
          >
            <div className="mode-cards">
              {/* Brand Mode */}
              <motion.div
                className={`mode-card ${selectedMode === 'brand' ? 'selected' : ''}`}
                onClick={() => setSelectedMode('brand')}
                whileHover={{ y: -4 }}
                whileTap={{ scale: 0.98 }}
              >
                <div className="mode-card-content">
                  <div className="mode-icon">
                    <Crown size={28} />
                  </div>
                  <h3>Brand Mode</h3>
                  <p>Create luxury brand advertisements with AI-researched brand identity and cinematography.</p>
                  <span className="mode-tag">Premium Brands</span>
                </div>
              </motion.div>

              {/* Prompt Mode */}
              <motion.div
                className={`mode-card ${selectedMode === 'prompt' ? 'selected' : ''}`}
                onClick={() => setSelectedMode('prompt')}
                whileHover={{ y: -4 }}
                whileTap={{ scale: 0.98 }}
              >
                <div className="mode-card-content">
                  <div className="mode-icon">
                    <Sparkles size={28} />
                  </div>
                  <h3>Prompt Mode</h3>
                  <p>Transform any creative concept into a polished video with AI prompt enhancement.</p>
                  <span className="mode-tag">Most Popular</span>
                </div>
              </motion.div>

              {/* Animation Mode */}
              <motion.div
                className={`mode-card ${selectedMode === 'animation' ? 'selected' : ''}`}
                onClick={() => setSelectedMode('animation')}
                whileHover={{ y: -4 }}
                whileTap={{ scale: 0.98 }}
              >
                <div className="mode-card-content">
                  <div className="mode-icon">
                    <Palette size={28} />
                  </div>
                  <h3>Animation Mode</h3>
                  <p>Generate stunning 3D Pixar-style animated videos for stories and characters.</p>
                  <span className="mode-tag">3D Animation</span>
                </div>
              </motion.div>
            </div>
          </motion.section>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <main className="main-content">
        <AnimatePresence mode="wait">
          {/* Form State */}
          {appState === 'form' && (
            <motion.div
              className="form-container"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ delay: 0.2 }}
            >
              <form className="form-card" onSubmit={handleSubmit}>
                {/* Brand Mode Fields */}
                {selectedMode === 'brand' && (
                  <motion.div
                    initial={{ opacity: 0, x: -20 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: 20 }}
                  >
                    <div className="form-group">
                      <label className="form-label">Brand Name</label>
                      <input
                        type="text"
                        className="form-input"
                        placeholder="e.g., Hermès, Rolex, Chanel..."
                        value={brandName}
                        onChange={(e) => setBrandName(e.target.value)}
                      />
                    </div>
                  </motion.div>
                )}

                {/* Prompt Mode Fields */}
                {selectedMode === 'prompt' && (
                  <motion.div
                    initial={{ opacity: 0, x: -20 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: 20 }}
                  >
                    <div className="form-group">
                      <label className="form-label">Video Concept</label>
                      <textarea
                        className="form-textarea"
                        placeholder="Describe your video concept... e.g., A cat playing piano in a cozy Parisian café at sunset, with warm golden light streaming through vintage windows."
                        value={prompt}
                        onChange={(e) => setPrompt(e.target.value)}
                      />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Topic (Optional)</label>
                      <input
                        type="text"
                        className="form-input"
                        placeholder="e.g., Music, Travel, Technology..."
                        value={topic}
                        onChange={(e) => setTopic(e.target.value)}
                      />
                    </div>
                  </motion.div>
                )}

                {/* Animation Mode Fields */}
                {selectedMode === 'animation' && (
                  <motion.div
                    initial={{ opacity: 0, x: -20 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: 20 }}
                  >
                    <div className="form-group">
                      <label className="form-label">Animation Concept</label>
                      <textarea
                        className="form-textarea"
                        placeholder="Describe your animation... e.g., A brave little robot exploring a magical forest filled with glowing mushrooms and friendly woodland creatures."
                        value={prompt}
                        onChange={(e) => setPrompt(e.target.value)}
                      />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Category</label>
                      <div className="category-selector">
                        {CATEGORY_OPTIONS.map((cat) => (
                          <motion.div
                            key={cat.value}
                            className={`category-option ${category === cat.value ? 'selected' : ''}`}
                            onClick={() => setCategory(cat.value)}
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                          >
                            <div className="category-option-icon">{cat.icon}</div>
                            <div className="category-option-label">{cat.label}</div>
                            <div className="category-option-desc">{cat.description}</div>
                          </motion.div>
                        ))}
                      </div>
                    </div>
                  </motion.div>
                )}

                {/* Common Fields */}
                <div className="form-group">
                  <label className="form-label">Visual Style</label>
                  <div className="style-selector">
                    {STYLE_OPTIONS.map((s) => (
                      <motion.div
                        key={s.value}
                        className={`style-option ${style === s.value ? 'selected' : ''}`}
                        onClick={() => setStyle(s.value)}
                        whileHover={{ scale: 1.05 }}
                        whileTap={{ scale: 0.95 }}
                      >
                        <div className="style-option-icon">{s.icon}</div>
                        <div className="style-option-label">{s.label}</div>
                      </motion.div>
                    ))}
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group">
                    <label className="form-label">
                      <Clock size={14} style={{ marginRight: '6px', verticalAlign: 'middle' }} />
                      Duration
                    </label>
                    <div className="duration-slider">
                      <input
                        type="range"
                        className="slider-input"
                        min={15}
                        max={60}
                        step={5}
                        value={duration}
                        onChange={(e) => setDuration(Number(e.target.value))}
                      />
                      <div className="slider-value">{duration}s</div>
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label">Options</label>
                    <label className="checkbox-group">
                      <input
                        type="checkbox"
                        className="checkbox-input"
                        checked={skipEvaluation}
                        onChange={(e) => setSkipEvaluation(e.target.checked)}
                      />
                      <span className="checkbox-label">Skip AI Evaluation</span>
                    </label>
                  </div>
                </div>

                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    style={{
                      padding: '12px 16px',
                      background: 'rgba(244, 63, 94, 0.1)',
                      border: '1px solid rgba(244, 63, 94, 0.3)',
                      borderRadius: '8px',
                      color: '#f43f5e',
                      fontSize: '0.875rem',
                      marginBottom: '24px',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                    }}
                  >
                    <AlertCircle size={16} />
                    {error}
                  </motion.div>
                )}

                <motion.button
                  type="submit"
                  className="submit-button"
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                >
                  <Film size={20} />
                  Generate Video
                  <Zap size={16} />
                </motion.button>
              </form>
            </motion.div>
          )}

          {/* Processing State */}
          {appState === 'processing' && (
            <motion.div
              className="progress-section"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
            >
              <div className="progress-card">
                <div className="progress-header">
                  <h3>Creating Your Video</h3>
                  <p>Our AI is crafting your cinematic masterpiece</p>
                </div>

                {/* Pipeline Steps */}
                <div className="pipeline-steps">
                  {PIPELINE_STAGES.map((stage, index) => {
                    const currentIndex = getCurrentStageIndex()
                    const isCompleted = index < currentIndex
                    const isActive = index === currentIndex
                    const Icon = stage.icon

                    return (
                      <motion.div
                        key={stage.id}
                        className={`pipeline-step ${isCompleted ? 'completed' : ''} ${isActive ? 'active' : ''}`}
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: index * 0.1 }}
                      >
                        <div className="step-icon">
                          {isCompleted ? <CheckCircle size={20} /> : <Icon size={20} />}
                        </div>
                        <span className="step-label">{stage.label}</span>
                      </motion.div>
                    )
                  })}
                </div>

                {/* Progress Bar */}
                <div className="progress-bar-container">
                  <div className="progress-bar-bg">
                    <motion.div
                      className="progress-bar-fill"
                      initial={{ width: 0 }}
                      animate={{ width: `${jobStatus?.progress || 0}%` }}
                      transition={{ duration: 0.5 }}
                    />
                  </div>
                  <motion.div
                    className="progress-percentage"
                    key={jobStatus?.progress}
                    initial={{ scale: 1.2 }}
                    animate={{ scale: 1 }}
                  >
                    {jobStatus?.progress || 0}%
                  </motion.div>
                  <p className="progress-message">{jobStatus?.message}</p>
                </div>

                {/* Film Strip Animation */}
                <div className="film-strip">
                  {[...Array(5)].map((_, i) => (
                    <div key={i} className="film-frame" />
                  ))}
                </div>
              </div>
            </motion.div>
          )}

          {/* Complete State */}
          {appState === 'complete' && jobStatus?.video_url && (
            <motion.div
              className="result-section"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
            >
              <div className="result-card">
                <div className="result-header">
                  <motion.div
                    className="success-icon"
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ type: 'spring', damping: 10 }}
                  >
                    <CheckCircle size={32} />
                  </motion.div>
                  <h3>Your Video is Ready!</h3>
                  <p>Your AI-generated video advertisement has been created successfully.</p>
                </div>

                <div className="video-container">
                  <video
                    ref={videoRef}
                    className="video-player"
                    src={`${API_BASE}${jobStatus.video_url}`}
                    controls
                    autoPlay
                    loop
                  />
                </div>

                <div className="result-actions">
                  <motion.a
                    href={`${API_BASE}${jobStatus.video_url}`}
                    download
                    className="action-button primary"
                    whileHover={{ scale: 1.02, y: -2 }}
                    whileTap={{ scale: 0.98 }}
                  >
                    <Download size={18} />
                    Download Video
                  </motion.a>
                  <motion.button
                    className="action-button"
                    onClick={handleReset}
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                  >
                    <RefreshCw size={18} />
                    Create Another
                  </motion.button>
                </div>
              </div>
            </motion.div>
          )}

          {/* Error State */}
          {appState === 'error' && (
            <motion.div
              className="error-section"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
            >
              <div className="error-card">
                <div className="error-icon">
                  <AlertCircle size={32} />
                </div>
                <h3>Generation Failed</h3>
                <p>{error || 'An unexpected error occurred while generating your video.'}</p>
                <motion.button
                  className="retry-button"
                  onClick={handleReset}
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                >
                  <RefreshCw size={18} />
                  Try Again
                </motion.button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      {/* Footer */}
      <footer className="footer">
        <p>Powered by Google Veo 2, Gemini 2.0, and ElevenLabs</p>
        <div className="footer-links">
          <a href="#">Documentation</a>
          <a href="#">API Reference</a>
          <a href="#">Support</a>
        </div>
      </footer>
    </div>
  )
}

export default App
