const PLAYER = /^[A-Za-z0-9_]{3,16}$/;

export function isPlayerName(name: string): boolean {
  return PLAYER.test(name);
}
