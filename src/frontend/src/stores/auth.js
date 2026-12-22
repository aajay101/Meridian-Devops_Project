import { defineStore } from 'pinia'
import { ref } from 'vue'
import { clearAccountDrafts, clearOtherDrafts } from './assessmentDraft'
import { login as apiLogin, registerStudent as apiRegisterStudent, registerCompany as apiRegisterCompany, logout as apiLogout, getMe } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const loading = ref(false)
  const error = ref(null)
  let logoutGuard
  const logoutError = ref('')
  const setLogoutGuard = guard => { logoutGuard = guard }

  const fetchUser = async () => {
    try {
      const response = await getMe()
      if (response.data.authenticated) {
        clearOtherDrafts(response.data.user_id)
        user.value = response.data
      } else {
        user.value = null
      }
    } catch (err) {
      user.value = null
    }
  }

  const login = async (email, password, role) => {
    loading.value = true
    error.value = null
    try {
      const response = await apiLogin(email, password, role)
      if (response.data.success) {
        await fetchUser()
        return response.data.role
      }
    } catch (err) {
      if (err.response && err.response.data) {
        error.value = err.response.data.error
      } else {
        error.value = 'server_error'
      }
      throw err
    } finally {
      loading.value = false
    }
  }

  const registerStudent = async (data) => {
    loading.value = true
    error.value = null
    try {
      await apiRegisterStudent(data)
      return true
    } catch (err) {
      if (err.response && err.response.data) {
        error.value = err.response.data.error
      } else {
        error.value = 'server_error'
      }
      throw err
    } finally {
      loading.value = false
    }
  }

  const registerCompany = async (data) => {
    loading.value = true
    error.value = null
    try {
      await apiRegisterCompany(data)
      return true
    } catch (err) {
      if (err.response && err.response.data) {
        error.value = err.response.data.error
      } else {
        error.value = 'server_error'
      }
      throw err
    } finally {
      loading.value = false
    }
  }

  const logout = async () => {
    logoutError.value = ''
    const account = user.value
    if (logoutGuard && !(await logoutGuard())) return false
    if (user.value !== account) return false
    try {
      const { data, status } = await apiLogout()
      const expired = status === 401 && data?.error === 'unauthorized'
      if (!expired && data?.success !== true) {
        logoutError.value = 'Logout was not confirmed. Please try again.'
        return false
      }
    } catch {
      logoutError.value = 'Could not confirm logout. Check your connection and try again.'
      return false
    }
    if (user.value !== account) return false
    clearAccountDrafts(account?.user_id)
    user.value = null
    return true
  }

  return { user, loading, error, fetchUser, login, registerStudent, registerCompany, logout, logoutError, setLogoutGuard }
})
