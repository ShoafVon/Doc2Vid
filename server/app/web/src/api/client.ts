import axios from 'axios';

export const api = axios.create({
  baseURL: '/api',
  timeout: 300000, // 5 min for LLM calls
});
