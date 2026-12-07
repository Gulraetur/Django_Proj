<template>
  <nav class="bg-light vh-100 p-3 border-end" style="width: 250px; min-height: 100%;">
    <ul class="nav flex-column">
      <li class="nav-item"><router-link class="nav-link" to="/">Главная</router-link></li>
      <li class="nav-item"><router-link class="nav-link" to="/catalog">Каталог</router-link></li>
      <li class="nav-item"><router-link class="nav-link" to="/feedback">Обратная связь</router-link></li>
      <li v-if="isModerator" class="nav-item"><router-link class="nav-link" to="/moderation">Модерация споров</router-link></li>
      <li class="nav-item"><router-link class="nav-link" to="/profile">Профиль</router-link></li>
    </ul>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const isModerator = computed(() => auth.user?.role === 'moderator')
</script>

<style scoped>
.router-link-active { font-weight: bold; color: #0d6efd !important; }
</style>
