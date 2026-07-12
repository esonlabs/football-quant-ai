/**
 * JSON-LD 注入器
 * 接受任意结构化数据对象,serialize 为合法 JSON 并通过 <script type="application/ld+json"> 注入。
 */
import * as React from "react";

export function JsonLd({ data }: { data: unknown }) {
  const json = JSON.stringify(data).replace(/</g, "\\u003c");
  return (
    <script
      type="application/ld+json"
      // eslint-disable-next-line react/no-danger
      dangerouslySetInnerHTML={{ __html: json }}
    />
  );
}
