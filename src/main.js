import { createApp } from 'vue'
import 'bootstrap/dist/css/bootstrap.min.css'
import './assets/app.css'
import App from './App.vue'
const mq = window.matchMedia('(prefers-color-scheme: dark)')
const setTheme = () => document.documentElement.setAttribute('data-bs-theme', mq.matches ? 'dark' : 'light')
setTheme(); mq.addEventListener('change', setTheme)
createApp(App).mount('#app')
