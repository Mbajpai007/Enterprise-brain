import React, { useEffect, useRef, useState } from 'react';
import * as d3 from 'd3';
import { api } from '../api';
import type { GraphData, GraphNode, GraphLink, GraphStats } from '../api';
import { 
  RotateCcw, 
  X, 
  Sparkles, 
  Info, 
  Maximize2,
  RefreshCw,
} from 'lucide-react';

interface GraphViewProps {
  initialFocusNodeId?: string;
  initialFocusType?: 'User' | 'Skill';
}

const COLOR_MAP: Record<string, string> = {
  User: '#38bdf8',       // Cyan / Light Blue
  Skill: '#34d399',      // Emerald / Mint
  Department: '#a855f7', // Purple
  Project: '#fbbf24',    // Amber / Gold
};

const RADIUS_MAP: Record<string, number> = {
  Department: 24,
  Project: 20,
  Skill: 16,
  User: 14,
};

export const GraphView: React.FC<GraphViewProps> = ({
  initialFocusNodeId,
  initialFocusType,
}) => {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [data, setData] = useState<GraphData | null>(null);
  const [stats, setStats] = useState<GraphStats | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [graphNotice, setGraphNotice] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [filterTypes, setFilterTypes] = useState<Record<string, boolean>>({
    User: true,
    Skill: true,
    Department: true,
    Project: true,
  });
  const [activeFocus, setActiveFocus] = useState<{ id: string; type: string } | null>(
    initialFocusNodeId && initialFocusType
      ? { id: initialFocusNodeId, type: initialFocusType }
      : null
  );

  const [reloadTick, setReloadTick] = useState<number>(0);

  // Load stats
  useEffect(() => {
    api.getGraphStats()
      .then(setStats)
      .catch((err) => console.error('Failed to load graph stats:', err));
  }, [reloadTick]);

  // Load Graph Data based on active focus or overview
  useEffect(() => {
    setLoading(true);
    const fetchData = async () => {
      try {
        let result: GraphData;
        if (activeFocus) {
          if (activeFocus.type === 'User') {
            result = await api.getUserGraph(activeFocus.id);
          } else if (activeFocus.type === 'Skill') {
            result = await api.getSkillGraph(activeFocus.id);
          } else {
            result = await api.getGraphOverview(35);
          }
        } else {
          result = await api.getGraphOverview(35);
        }
        setData(result);
        if (activeFocus) {
          const focused = result.nodes.find((n) => n.id === activeFocus.id);
          if (focused) setSelectedNode(focused);
        }
      } catch (err) {
        console.error('Failed to load graph data:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [activeFocus, reloadTick]);

  const showGraphNotice = (msg: string) => {
    setGraphNotice(msg);
    setTimeout(() => setGraphNotice(null), 5000);
  };

  const handleSyncGraph = async () => {
    setSyncing(true);
    try {
      const res = await api.syncGraph(false);
      setStats(res.stats);
      setReloadTick((t) => t + 1);
      showGraphNotice(res.message);
    } catch (err: any) {
      showGraphNotice(`Sync error: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  // Render D3 Simulation
  useEffect(() => {
    if (!svgRef.current || !data || data.nodes.length === 0) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();

    const width = svgRef.current.clientWidth || 900;
    const height = svgRef.current.clientHeight || 650;

    // Filter nodes based on active type toggles
    const activeNodes = data.nodes.filter((n) => filterTypes[n.type] !== false);
    const activeNodeIds = new Set(activeNodes.map((n) => n.id));

    const activeLinks = data.links.filter((l) => {
      const sourceId = typeof l.source === 'object' ? (l.source as any).id : l.source;
      const targetId = typeof l.target === 'object' ? (l.target as any).id : l.target;
      return activeNodeIds.has(sourceId) && activeNodeIds.has(targetId);
    });

    // Deep clone nodes and links so D3 mutation doesn't taint React state
    const nodes: GraphNode[] = activeNodes.map((d) => ({ ...d }));
    const links: GraphLink[] = activeLinks.map((d) => ({
      ...d,
      source: typeof d.source === 'object' ? (d.source as any).id : d.source,
      target: typeof d.target === 'object' ? (d.target as any).id : d.target,
    }));

    // SVG container group with zoom
    const container = svg.append('g').attr('class', 'graph-container');

    const zoom = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.2, 4])
      .on('zoom', (event) => {
        container.attr('transform', event.transform);
      });

    svg.call(zoom);

    // Defs: Arrowhead markers & Glow filters
    const defs = svg.append('defs');
    
    // Glowing drop shadow filter
    const filter = defs.append('filter')
      .attr('id', 'glow')
      .attr('x', '-50%')
      .attr('y', '-50%')
      .attr('width', '200%')
      .attr('height', '200%');
    filter.append('feGaussianBlur').attr('stdDeviation', '4').attr('result', 'coloredBlur');
    const feMerge = filter.append('feMerge');
    feMerge.append('feMergeNode').attr('in', 'coloredBlur');
    feMerge.append('feMergeNode').attr('in', 'SourceGraphic');

    // Arrow markers for links
    defs.append('marker')
      .attr('id', 'arrow')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 22)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', 'rgba(148, 163, 184, 0.4)');

    // D3 Force Simulation
    const simulation = d3.forceSimulation<GraphNode>(nodes)
      .force('link', d3.forceLink<GraphNode, any>(links).id((d: any) => d.id).distance(90))
      .force('charge', d3.forceManyBody().strength(-240))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collide', d3.forceCollide().radius((d: any) => (RADIUS_MAP[d.type] || 16) + 12))
      .alphaDecay(0.04);

    // Draw Links
    const link = container.append('g')
      .attr('class', 'links')
      .selectAll('line')
      .data(links)
      .join('line')
      .attr('stroke', 'rgba(148, 163, 184, 0.25)')
      .attr('stroke-width', 1.5)
      .attr('marker-end', 'url(#arrow)');

    // Link Labels (Subtle)
    const linkText = container.append('g')
      .attr('class', 'link-labels')
      .selectAll('text')
      .data(links)
      .join('text')
      .text((d) => d.type.replace('_', ' ').toLowerCase())
      .attr('font-size', '9px')
      .attr('fill', 'rgba(148, 163, 184, 0.5)')
      .attr('text-anchor', 'middle')
      .attr('dy', -3);

    // Draw Nodes
    const node = container.append('g')
      .attr('class', 'nodes')
      .selectAll('g')
      .data(nodes)
      .join('g')
      .attr('class', 'node-group')
      .style('cursor', 'pointer')
      .call(
        (d3.drag<any, any>()
          .on('start', (event, d: any) => {
            if (!event.active) simulation.alphaTarget(0.3).restart();
            d.fx = d.x;
            d.fy = d.y;
          })
          .on('drag', (event, d: any) => {
            d.fx = event.x;
            d.fy = event.y;
          })
          .on('end', (event, d: any) => {
            if (!event.active) simulation.alphaTarget(0);
            d.fx = null;
            d.fy = null;
          })) as any
      );

    // Node outer glow ring on selection / focus
    node.append('circle')
      .attr('r', (d) => (RADIUS_MAP[d.type] || 16) + 4)
      .attr('fill', 'none')
      .attr('stroke', (d) => COLOR_MAP[d.type] || '#38bdf8')
      .attr('stroke-width', (d) => (selectedNode?.id === d.id ? 3 : 0))
      .attr('opacity', 0.8)
      .attr('filter', 'url(#glow)');

    // Main Node Circle
    node.append('circle')
      .attr('r', (d) => RADIUS_MAP[d.type] || 16)
      .attr('fill', (d) => COLOR_MAP[d.type] || '#38bdf8')
      .attr('fill-opacity', 0.9)
      .attr('stroke', '#0f172a')
      .attr('stroke-width', 2);

    // Node Label
    node.append('text')
      .text((d) => d.name)
      .attr('x', 0)
      .attr('y', (d) => (RADIUS_MAP[d.type] || 16) + 14)
      .attr('text-anchor', 'middle')
      .attr('font-size', '11px')
      .attr('font-weight', '500')
      .attr('fill', '#f1f5f9')
      .attr('paint-order', 'stroke')
      .attr('stroke', '#0a0d16')
      .attr('stroke-width', 3)
      .attr('stroke-linejoin', 'round');

    // Click handler on nodes
    node.on('click', (_event, d) => {
      setSelectedNode(d);
    });

    // Update positions on tick
    simulation.on('tick', () => {
      link
        .attr('x1', (d: any) => d.source.x)
        .attr('y1', (d: any) => d.source.y)
        .attr('x2', (d: any) => d.target.x)
        .attr('y2', (d: any) => d.target.y);

      linkText
        .attr('x', (d: any) => (d.source.x + d.target.x) / 2)
        .attr('y', (d: any) => (d.source.y + d.target.y) / 2);

      node.attr('transform', (d: any) => `translate(${d.x},${d.y})`);
    });

    return () => {
      simulation.stop();
    };
  }, [data, filterTypes, selectedNode]);

  // Center / Zoom helpers
  const handleResetZoom = () => {
    if (!svgRef.current) return;
    const svg = d3.select(svgRef.current);
    svg.transition().duration(500).call(
      (d3.zoom() as any).transform,
      d3.zoomIdentity
    );
  };

  const handleFocusNode = (node: GraphNode) => {
    if (node.type === 'User' || node.type === 'Skill') {
      setActiveFocus({ id: node.id, type: node.type });
    }
  };

  const handleResetToOverview = () => {
    setActiveFocus(null);
    setSelectedNode(null);
  };

  const toggleFilter = (type: string) => {
    setFilterTypes((prev) => ({ ...prev, [type]: !prev[type] }));
  };

  return (
    <div className="graph-view-wrapper">
      {graphNotice && (
        <div className="notification-toast">
          <span>{graphNotice}</span>
        </div>
      )}

      {/* Top Controls Bar */}
      <div className="graph-controls-bar glass-panel">
        <div className="stats-pills">
          {stats && (
            <>
              <span className="stat-pill">
                <strong>{stats.users}</strong> Users
              </span>
              <span className="stat-pill">
                <strong>{stats.skills}</strong> Skills
              </span>
              <span className="stat-pill">
                <strong>{stats.projects}</strong> Projects
              </span>
              <span className="stat-pill">
                <strong>{stats.departments}</strong> Depts
              </span>
              <span className="stat-pill highlight-pill">
                <strong>{stats.relationships}</strong> Relationships
              </span>
            </>
          )}
        </div>

        {/* Filter toggles */}
        <div className="filter-toggles">
          <span className="filter-label">Filter:</span>
          {Object.keys(COLOR_MAP).map((type) => (
            <button
              key={type}
              onClick={() => toggleFilter(type)}
              className={`filter-btn ${filterTypes[type] ? 'filter-btn-active' : ''}`}
              style={{
                borderColor: filterTypes[type] ? COLOR_MAP[type] : 'transparent',
              }}
            >
              <span
                className="filter-dot"
                style={{ backgroundColor: COLOR_MAP[type] }}
              ></span>
              {type}
            </button>
          ))}
        </div>

        {/* Reset Actions */}
        <div className="graph-actions">
          {activeFocus && (
            <button 
              onClick={handleResetToOverview} 
              className="action-btn-secondary"
              title="Show entire organization graph"
            >
              <RotateCcw size={14} /> Full Graph
            </button>
          )}
          <button
            onClick={handleSyncGraph}
            disabled={syncing}
            className="action-btn-secondary"
            title="Sync PostgreSQL data into Neo4j Knowledge Graph"
          >
            <RefreshCw size={14} className={syncing ? 'spin-icon' : ''} /> Sync Graph
          </button>
          <button 
            onClick={handleResetZoom} 
            className="action-btn-icon" 
            title="Reset Zoom"
          >
            <Maximize2 size={16} />
          </button>
        </div>
      </div>

      {/* Main Canvas Area */}
      <div className="canvas-container">
        {loading && (
          <div className="graph-loading-overlay">
            <div className="loading-spinner"></div>
            <span>Querying Neo4j Knowledge Graph...</span>
          </div>
        )}

        <svg ref={svgRef} className="graph-svg" />

        {/* Left Floating Legend */}
        <div className="graph-legend glass-panel">
          <div className="legend-title">Graph Entity Types</div>
          {Object.entries(COLOR_MAP).map(([type, color]) => (
            <div key={type} className="legend-item">
              <span className="legend-color-dot" style={{ backgroundColor: color }}></span>
              <span>{type}</span>
            </div>
          ))}
          <div className="legend-tip">
            <Info size={13} />
            <span>Click any node to inspect relationships</span>
          </div>
        </div>

        {/* Right Slide-out Node Inspector */}
        {selectedNode && (
          <div className="node-inspector glass-panel animate-fade-in">
            <div className="inspector-header">
              <div className="inspector-tag" style={{ backgroundColor: COLOR_MAP[selectedNode.type] + '22', color: COLOR_MAP[selectedNode.type] }}>
                {selectedNode.type}
              </div>
              <button 
                onClick={() => setSelectedNode(null)} 
                className="close-inspector-btn"
              >
                <X size={16} />
              </button>
            </div>

            <h3 className="inspector-title">{selectedNode.name}</h3>

            <div className="inspector-properties">
              {Object.entries(selectedNode.properties).map(([key, value]) => {
                if (!value) return null;
                return (
                  <div key={key} className="property-row">
                    <span className="prop-key">{key.replace('_', ' ')}:</span>
                    <span className="prop-value">{String(value)}</span>
                  </div>
                );
              })}
            </div>

            {/* Actions on this node */}
            <div className="inspector-actions">
              {(selectedNode.type === 'User' || selectedNode.type === 'Skill') && (
                <button
                  onClick={() => handleFocusNode(selectedNode)}
                  className="focus-node-btn"
                >
                  <Sparkles size={15} />
                  Focus Subgraph ({selectedNode.name})
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
