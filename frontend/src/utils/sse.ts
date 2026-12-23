export interface SSEEvent {
  event: string;
  data: any;
}

export interface SSEParser {
  push(chunk: string): void;
  flush(): void;
}

export function createSSEParser(onEvent: (ev: SSEEvent) => void): SSEParser {
  let buffer = "";

  function parseBlock(raw: string) {
    if (!raw.trim()) return;
    let event = "message";
    const dataLines: string[] = [];
    for (const line of raw.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
    }
    if (dataLines.length === 0) return;
    try {
      const data = JSON.parse(dataLines.join("\n"));
      onEvent({ event, data });
    } catch {
      // 忽略无法解析的事件
    }
  }

  function drain() {
    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      parseBlock(raw);
    }
  }

  return {
    push(chunk: string) {
      buffer += chunk.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
      drain();
    },
    flush() {
      if (buffer.trim()) {
        const raw = buffer;
        buffer = "";
        parseBlock(raw);
      }
    },
  };
}
