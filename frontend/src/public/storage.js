// Карты гостя запоминаются в его телефоне: по QR на стойке он попадёт сразу в свою карту, а не возьмёт вторую.
const KEY = 'myLoyaltyCards'

export const savedCards = () => {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {}
  } catch {
    return {}
  }
}

export const saveCard = (joinToken, cardToken) => {
  localStorage.setItem(KEY, JSON.stringify({ ...savedCards(), [joinToken]: cardToken }))
}
