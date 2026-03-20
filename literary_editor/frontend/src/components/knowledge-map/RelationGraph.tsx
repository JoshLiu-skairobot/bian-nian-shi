import type { KnowledgeEdge, KnowledgeNode } from "../../api/knowledgeMap";

interface RelationGraphProps {
  nodes: KnowledgeNode[];
  edges: KnowledgeEdge[];
  selectedNodeId: string | null;
  hoveredNodeId: string | null;
  selectedEdgeId: string | null;
  focusNodeId: string | null;
  onNodeSelect: (id: string) => void;
  onNodeHover: (id: string | null) => void;
  onEdgeSelect: (id: string) => void;
}

interface PositionedNode extends KnowledgeNode {
  px: number;
  py: number;
}

const VIEWBOX_WIDTH = 1200;
const VIEWBOX_HEIGHT = 720;

const nodeTypeColor: Record<string, string> = {
  character: "#5f8bff",
  event: "#ff8a5b",
  world_concept: "#58b17a",
  chapter_fact: "#8f78d8",
  review: "#f2b24d",
};

function placeNodes(nodes: KnowledgeNode[]): PositionedNode[] {
  const centerX = VIEWBOX_WIDTH / 2;
  const centerY = VIEWBOX_HEIGHT / 2;
  const grouped = new Map<string, KnowledgeNode[]>();
  for (const node of nodes) {
    const bucket = grouped.get(node.type) ?? [];
    bucket.push(node);
    grouped.set(node.type, bucket);
  }

  const typeEntries = [...grouped.entries()];
  const baseRadius = 110;

  return typeEntries.flatMap(([nodeType, group], groupIndex) => {
    const groupRadius = baseRadius + groupIndex * 78;
    return group.map((node, nodeIndex) => {
      if (typeof node.x === "number" && typeof node.y === "number") {
        return { ...node, px: node.x, py: node.y };
      }
      const angle = (Math.PI * 2 * nodeIndex) / Math.max(1, group.length);
      return {
        ...node,
        type: nodeType as KnowledgeNode["type"],
        px: centerX + Math.cos(angle) * groupRadius,
        py: centerY + Math.sin(angle) * groupRadius,
      };
    });
  });
}

export default function RelationGraph({
  nodes,
  edges,
  selectedNodeId,
  hoveredNodeId,
  selectedEdgeId,
  focusNodeId,
  onNodeSelect,
  onNodeHover,
  onEdgeSelect,
}: RelationGraphProps) {
  const positionedNodes = placeNodes(nodes);
  const byId = new Map(positionedNodes.map((node) => [node.id, node]));
  const activeNodeId = hoveredNodeId || selectedNodeId || focusNodeId;

  return (
    <svg className="graph-svg" viewBox={`0 0 ${VIEWBOX_WIDTH} ${VIEWBOX_HEIGHT}`}>
      <defs>
        <marker
          id="knowledge-arrow"
          markerWidth="10"
          markerHeight="10"
          refX="8"
          refY="3"
          orient="auto"
          markerUnits="strokeWidth"
        >
          <path d="M0,0 L0,6 L9,3 z" fill="#aab5d5" />
        </marker>
      </defs>

      {edges.map((edge) => {
        const source = byId.get(edge.source);
        const target = byId.get(edge.target);
        if (!source || !target) {
          return null;
        }
        const midpointX = (source.px + target.px) / 2;
        const midpointY = (source.py + target.py) / 2;
        const edgeIsActive =
          edge.id === selectedEdgeId ||
          edge.source === activeNodeId ||
          edge.target === activeNodeId;
        const edgeIsDimmed =
          !!activeNodeId && edge.source !== activeNodeId && edge.target !== activeNodeId;

        return (
          <g key={edge.id} onClick={() => onEdgeSelect(edge.id)}>
            <line
              x1={source.px}
              y1={source.py}
              x2={target.px}
              y2={target.py}
              markerEnd="url(#knowledge-arrow)"
              className={`edge-line${edgeIsActive ? " is-active" : ""}${edgeIsDimmed ? " is-dimmed" : ""}`}
            />
            {!!edge.label && (
              <text x={midpointX} y={midpointY - 4} className="edge-label">
                {edge.label}
              </text>
            )}
          </g>
        );
      })}

      {positionedNodes.map((node) => {
        const nodeIsActive =
          node.id === selectedNodeId || node.id === hoveredNodeId || node.id === focusNodeId;
        const nodeIsDimmed = !!activeNodeId && node.id !== activeNodeId;
        return (
          <g
            key={node.id}
            transform={`translate(${node.px} ${node.py})`}
            onMouseEnter={() => onNodeHover(node.id)}
            onMouseLeave={() => onNodeHover(null)}
            onClick={() => onNodeSelect(node.id)}
          >
            <circle
              r={22}
              fill={nodeTypeColor[node.type] ?? "#5f8bff"}
              className={`node-circle${nodeIsActive ? " is-active" : ""}${nodeIsDimmed ? " is-dimmed" : ""}`}
            />
            <text y={40} className="node-label">
              {node.label || node.id}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

