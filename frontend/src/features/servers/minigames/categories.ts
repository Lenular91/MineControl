export interface Category<Game> {
  name: string;
  games: Game[];
}

/** The games under the name of their category, both in the order the server gives. */
export function byCategory<Game extends { category: string }>(games: Game[]): Category<Game>[] {
  const groups = new Map<string, Game[]>();
  for (const game of games) {
    const group = groups.get(game.category);
    if (group) group.push(game);
    else groups.set(game.category, [game]);
  }
  return [...groups].map(([name, group]) => ({ name, games: group }));
}
