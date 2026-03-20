import { describe, expect, it } from "vitest";
import type { Character } from "../types";
import { mergeCharacter, sortCharacters } from "./characterListState";

function buildCharacter(id: string, name: string, extra?: Partial<Character>): Character {
  return {
    id,
    project_id: "project-1",
    name,
    ov_uri: "",
    aliases: "[]",
    description: "",
    personality: "",
    background: "",
    relationships: "[]",
    portrait_url: "",
    created_at: "2026-03-19T00:00:00",
    updated_at: "2026-03-19T00:00:00",
    ...extra,
  };
}

describe("characterListState", () => {
  it("keeps both Chinese and English characters when sorting", () => {
    const source = [
      buildCharacter("zh-1", "测试角色Alpha"),
      buildCharacter("en-1", "English Hero Beta"),
    ];

    const result = sortCharacters(source);

    expect(result).toHaveLength(2);
    expect(result.map((item) => item.name)).toEqual(
      expect.arrayContaining(["测试角色Alpha", "English Hero Beta"])
    );
  });

  it("merges a created Chinese character without dropping an English one", () => {
    const existing = [buildCharacter("en-1", "English Hero Beta")];

    const result = mergeCharacter(existing, buildCharacter("zh-1", "测试角色Alpha"));

    expect(result).toHaveLength(2);
    expect(result.map((item) => item.name)).toEqual(
      expect.arrayContaining(["English Hero Beta", "测试角色Alpha"])
    );
  });

  it("replaces the same id instead of keeping stale duplicates", () => {
    const existing = [
      buildCharacter("same-id", "Old Name", { description: "old" }),
      buildCharacter("en-1", "English Hero Beta"),
    ];

    const result = mergeCharacter(
      existing,
      buildCharacter("same-id", "新名字", { description: "new" })
    );

    expect(result).toHaveLength(2);
    expect(result.filter((item) => item.id === "same-id")).toHaveLength(1);
    expect(result.find((item) => item.id === "same-id")?.name).toBe("新名字");
  });
});
