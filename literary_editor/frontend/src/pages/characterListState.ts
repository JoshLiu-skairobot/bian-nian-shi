import type { Character } from "../types";

export function sortCharacters(characters: Character[]): Character[] {
  return [...characters].sort((left, right) => left.name.localeCompare(right.name));
}

export function mergeCharacter(characters: Character[], character: Character): Character[] {
  return sortCharacters([...characters.filter((item) => item.id !== character.id), character]);
}
