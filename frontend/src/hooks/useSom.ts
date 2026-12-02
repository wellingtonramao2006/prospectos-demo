
const SONS = {
  "busca-maps-concluida": "/sounds/busca-maps-concluida.mp3",
  "analise-instagram-concluida": "/sounds/analise-instagram-concluida.mp3",
  "followup-marcado": "/sounds/followup-marcado.mp3",
  "card-movido": "/sounds/card-movido.mp3",
  copiado: "/sounds/copiado.mp3",
  "lead-fechou": "/sounds/lead-fechou.mp3",
  "apagar-lead": "/sounds/apagar-lead.mp3",
} as const

export type NomeSom = keyof typeof SONS

// Sem mídia de origem incerta na demonstração pública.
export function tocarSom(_nome: NomeSom): void {}
