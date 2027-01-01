/**
 * Понятное объяснение сетевых ошибок подключения Android → ПК.
 */
export function explainConnectionError(raw) {
  const msg = String(raw || 'Ошибка подключения');
  const toMatch = msg.match(/to \/(\d+\.\d+)\.\d+\.\d+/);
  const fromMatch = msg.match(/from \/(\d+\.\d+)\.\d+\.\d+/);
  if (toMatch && fromMatch && toMatch[1] !== fromMatch[1]) {
    return `${msg}\n\nТелефон (${fromMatch[1]}.x.x) и ПК (${toMatch[1]}.x.x) находятся в разных подсетях. Подключите телефон к той же Wi-Fi-сети, что и ПК, либо используйте QR-режим «Через интернет» / Tailscale.`;
  }
  if (/timeout|10000ms|failed to connect|ECONNREFUSED|Network is unreachable/i.test(msg)) {
    return `${msg}\n\nПроверьте: 1) телефон и ПК в одной Wi-Fi-сети; 2) на ПК разрешён порт 8765 в брандмауэре (Настройки → Подключение → «Разрешить JARVIS в брандмауэре Windows»); 3) JARVIS запущен на ПК; 4) для доступа из другой сети используйте QR-режим «Через интернет».`;
  }
  return msg;
}
