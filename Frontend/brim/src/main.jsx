import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/red-hat-display'
import '@fontsource-variable/red-hat-text'
import '@fontsource-variable/anek-devanagari'
import './styles.css'
import App from './App'

createRoot(document.getElementById('root')).render(<BrowserRouter><App /></BrowserRouter>)
