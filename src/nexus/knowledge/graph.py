"""Knowledge Graph - Triple storage with graph traversal and inference."""

import sqlite3
import json
import threading
import time
import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class RelationType(Enum):
    """Types of relations in the knowledge graph."""

    IS_A = "is_a"
    HAS_A = "has_a"
    PART_OF = "part_of"
    RELATED_TO = "related_to"
    DEPENDS_ON = "depends_on"
    CAUSES = "causes"
    PREVENTS = "prevents"
    SIMILAR_TO = "similar_to"
    OPPOSITE_OF = "opposite_of"
    CUSTOM = "custom"


@dataclass
class Triple:
    """A knowledge graph triple (subject, predicate, object)."""

    subject: str
    predicate: str
    object: str
    confidence: float = 1.0
    source: str = "unknown"
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "subject": self.subject,
            "predicate": self.predicate,
            "object": self.object,
            "confidence": self.confidence,
            "source": self.source,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass
class Entity:
    """An entity in the knowledge graph."""

    name: str
    entity_type: str = "unknown"
    properties: Dict[str, Any] = field(default_factory=dict)
    aliases: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "entity_type": self.entity_type,
            "properties": self.properties,
            "aliases": self.aliases,
            "created_at": self.created_at,
        }


@dataclass
class GraphPath:
    """A path through the knowledge graph."""

    nodes: List[str]
    edges: List[str]
    confidence: float = 1.0

    def length(self) -> int:
        return len(self.edges)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "confidence": self.confidence,
            "length": self.length(),
        }


class KnowledgeGraph:
    """Knowledge graph with triple storage and inference."""

    def __init__(self, db_path: Optional[str] = None):
        self._db_path = db_path or ":memory:"
        self._lock = threading.RLock()
        self._triple_counter = 0
        self._in_memory_triples: Dict[str, Triple] = {}
        self._entities: Dict[str, Entity] = {}
        self._outgoing: Dict[str, List[Triple]] = defaultdict(list)
        self._incoming: Dict[str, List[Triple]] = defaultdict(list)
        self._predicate_index: Dict[str, List[Triple]] = defaultdict(list)

        if self._db_path != ":memory:":
            self._init_db()

        self._stats = {
            "triples_added": 0,
            "triples_deleted": 0,
            "queries_executed": 0,
            "inferences_made": 0,
        }

    def _init_db(self) -> None:
        """Initialize SQLite database for persistence."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS triples (
                id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                predicate TEXT NOT NULL,
                object TEXT NOT NULL,
                confidence REAL DEFAULT 1.0,
                source TEXT DEFAULT 'unknown',
                metadata TEXT DEFAULT '{}',
                created_at REAL
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_subject ON triples(subject)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_object ON triples(object)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_predicate ON triples(predicate)
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                name TEXT PRIMARY KEY,
                entity_type TEXT DEFAULT 'unknown',
                properties TEXT DEFAULT '{}',
                aliases TEXT DEFAULT '[]',
                created_at REAL
            )
        """)

        conn.commit()
        conn.close()

    def add_triple(
        self,
        subject: str,
        predicate: str,
        object: str,
        confidence: float = 1.0,
        source: str = "unknown",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Triple:
        """Add a triple to the knowledge graph."""
        with self._lock:
            self._triple_counter += 1
            triple = Triple(
                id=f"triple_{self._triple_counter}",
                subject=subject,
                predicate=predicate,
                object=object,
                confidence=confidence,
                source=source,
                metadata=metadata or {},
            )

            self._in_memory_triples[triple.id] = triple
            self._outgoing[subject].append(triple)
            self._incoming[object].append(triple)
            self._predicate_index[predicate].append(triple)

            self._stats["triples_added"] += 1

            if self._db_path != ":memory:":
                self._persist_triple(triple)

            logger.debug(f"Added triple: {subject} {predicate} {object}")
            return triple

    def _persist_triple(self, triple: Triple) -> None:
        """Persist triple to database."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO triples 
            (id, subject, predicate, object, confidence, source, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                triple.id,
                triple.subject,
                triple.predicate,
                triple.object,
                triple.confidence,
                triple.source,
                json.dumps(triple.metadata),
                triple.created_at,
            ),
        )

        conn.commit()
        conn.close()

    def add_entity(
        self,
        name: str,
        entity_type: str = "unknown",
        properties: Optional[Dict[str, Any]] = None,
        aliases: Optional[List[str]] = None,
    ) -> Entity:
        """Add an entity to the knowledge graph."""
        with self._lock:
            entity = Entity(
                name=name,
                entity_type=entity_type,
                properties=properties or {},
                aliases=aliases or [],
            )

            self._entities[name] = entity

            if self._db_path != ":memory:":
                self._persist_entity(entity)

            return entity

    def _persist_entity(self, entity: Entity) -> None:
        """Persist entity to database."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO entities
            (name, entity_type, properties, aliases, created_at)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                entity.name,
                entity.entity_type,
                json.dumps(entity.properties),
                json.dumps(entity.aliases),
                entity.created_at,
            ),
        )

        conn.commit()
        conn.close()

    def get_entity(self, name: str) -> Optional[Entity]:
        """Get an entity by name."""
        return self._entities.get(name)

    def query(
        self,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        object: Optional[str] = None,
    ) -> List[Triple]:
        """Query triples by subject, predicate, and/or object."""
        with self._lock:
            self._stats["queries_executed"] += 1

            results = []

            if subject and predicate and object:
                results = [
                    t
                    for t in self._outgoing.get(subject, [])
                    if t.predicate == predicate and t.object == object
                ]
            elif subject and predicate:
                results = [t for t in self._outgoing.get(subject, []) if t.predicate == predicate]
            elif subject:
                results = list(self._outgoing.get(subject, []))
            elif object and predicate:
                results = [t for t in self._incoming.get(object, []) if t.predicate == predicate]
            elif object:
                results = list(self._incoming.get(object, []))
            elif predicate:
                results = list(self._predicate_index.get(predicate, []))
            else:
                results = list(self._in_memory_triples.values())

            return results

    def get_relations(self, entity: str, direction: str = "out") -> List[Triple]:
        """Get all relations for an entity."""
        if direction == "out":
            return list(self._outgoing.get(entity, []))
        elif direction == "in":
            return list(self._incoming.get(entity, []))
        else:
            return list(self._outgoing.get(entity, [])) + list(self._incoming.get(entity, []))

    def find_path(
        self,
        start: str,
        end: str,
        max_depth: int = 5,
        predicates: Optional[List[str]] = None,
    ) -> Optional[GraphPath]:
        """Find a path between two entities."""
        with self._lock:
            if start == end:
                return GraphPath(nodes=[start], edges=[], confidence=1.0)

            visited: Set[str] = set()
            queue: List[Tuple[str, List[str], List[str], float]] = [(start, [start], [], 1.0)]

            while queue:
                current, nodes, edges, confidence = queue.pop(0)

                if len(nodes) > max_depth:
                    continue

                if current in visited:
                    continue

                visited.add(current)

                for triple in self._outgoing.get(current, []):
                    if predicates and triple.predicate not in predicates:
                        continue

                    new_nodes = nodes + [triple.object]
                    new_edges = edges + [triple.predicate]
                    new_confidence = confidence * triple.confidence

                    if triple.object == end:
                        return GraphPath(
                            nodes=new_nodes,
                            edges=new_edges,
                            confidence=new_confidence,
                        )

                    if triple.object not in visited:
                        queue.append((triple.object, new_nodes, new_edges, new_confidence))

            return None

    def find_all_paths(
        self,
        start: str,
        end: str,
        max_depth: int = 5,
        limit: int = 10,
    ) -> List[GraphPath]:
        """Find all paths between two entities."""
        with self._lock:
            paths: List[GraphPath] = []
            visited_global: Set[str] = set()

            def dfs(
                current: str,
                nodes: List[str],
                edges: List[str],
                confidence: float,
                visited: Set[str],
            ):
                if len(paths) >= limit:
                    return

                if current == end and len(nodes) > 1:
                    paths.append(GraphPath(nodes=nodes, edges=edges, confidence=confidence))
                    return

                if len(nodes) > max_depth:
                    return

                for triple in self._outgoing.get(current, []):
                    if triple.object in visited:
                        continue

                    new_visited = visited | {triple.object}
                    dfs(
                        triple.object,
                        nodes + [triple.object],
                        edges + [triple.predicate],
                        confidence * triple.confidence,
                        new_visited,
                    )

            dfs(start, [start], [], 1.0, {start})
            return sorted(paths, key=lambda p: -p.confidence)

    def get_neighbors(self, entity: str, depth: int = 1) -> Set[str]:
        """Get all neighbors of an entity up to a certain depth."""
        with self._lock:
            visited: Set[str] = {entity}
            frontier: Set[str] = {entity}

            for _ in range(depth):
                new_frontier: Set[str] = set()

                for node in frontier:
                    for triple in self._outgoing.get(node, []):
                        if triple.object not in visited:
                            visited.add(triple.object)
                            new_frontier.add(triple.object)
                    for triple in self._incoming.get(node, []):
                        if triple.subject not in visited:
                            visited.add(triple.subject)
                            new_frontier.add(triple.subject)

                frontier = new_frontier

            return visited - {entity}

    def infer(self, subject: str, predicate: str) -> List[Tuple[str, float]]:
        """Infer objects for a subject-predicate pair using transitivity."""
        with self._lock:
            results: List[Tuple[str, float]] = []

            direct = self.query(subject=subject, predicate=predicate)
            for t in direct:
                results.append((t.object, t.confidence))

            if predicate == RelationType.IS_A.value:
                visited: Set[str] = set()
                queue = [(subject, 1.0)]

                while queue:
                    current, conf = queue.pop(0)

                    if current in visited:
                        continue
                    visited.add(current)

                    for t in self.query(subject=current, predicate=predicate):
                        if t.object not in visited:
                            inferred_conf = conf * t.confidence * 0.9
                            results.append((t.object, inferred_conf))
                            queue.append((t.object, inferred_conf))
                            self._stats["inferences_made"] += 1

            return results

    def delete_triple(self, triple_id: str) -> bool:
        """Delete a triple by ID."""
        with self._lock:
            triple = self._in_memory_triples.get(triple_id)
            if not triple:
                return False

            del self._in_memory_triples[triple_id]

            if triple in self._outgoing.get(triple.subject, []):
                self._outgoing[triple.subject].remove(triple)
            if triple in self._incoming.get(triple.object, []):
                self._incoming[triple.object].remove(triple)
            if triple in self._predicate_index.get(triple.predicate, []):
                self._predicate_index[triple.predicate].remove(triple)

            self._stats["triples_deleted"] += 1

            if self._db_path != ":memory:":
                conn = sqlite3.connect(self._db_path)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM triples WHERE id = ?", (triple_id,))
                conn.commit()
                conn.close()

            return True

    def get_stats(self) -> Dict[str, Any]:
        """Get knowledge graph statistics."""
        with self._lock:
            return {
                **self._stats,
                "total_triples": len(self._in_memory_triples),
                "total_entities": len(self._entities),
                "unique_subjects": len(self._outgoing),
                "unique_objects": len(self._incoming),
                "unique_predicates": len(self._predicate_index),
            }

    def clear(self) -> None:
        """Clear all data from the knowledge graph."""
        with self._lock:
            self._in_memory_triples.clear()
            self._entities.clear()
            self._outgoing.clear()
            self._incoming.clear()
            self._predicate_index.clear()

            if self._db_path != ":memory:":
                conn = sqlite3.connect(self._db_path)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM triples")
                cursor.execute("DELETE FROM entities")
                conn.commit()
                conn.close()

    def export_json(self) -> Dict[str, Any]:
        """Export knowledge graph to JSON."""
        with self._lock:
            return {
                "triples": [t.to_dict() for t in self._in_memory_triples.values()],
                "entities": [e.to_dict() for e in self._entities.values()],
                "stats": self.get_stats(),
            }

    def import_json(self, data: Dict[str, Any]) -> None:
        """Import knowledge graph from JSON."""
        with self._lock:
            self.clear()

            for triple_data in data.get("triples", []):
                triple = Triple(
                    id=triple_data.get("id"),
                    subject=triple_data["subject"],
                    predicate=triple_data["predicate"],
                    object=triple_data["object"],
                    confidence=triple_data.get("confidence", 1.0),
                    source=triple_data.get("source", "unknown"),
                    metadata=triple_data.get("metadata", {}),
                    created_at=triple_data.get("created_at", time.time()),
                )

                if triple.id:
                    self._in_memory_triples[triple.id] = triple
                else:
                    self._triple_counter += 1
                    triple.id = f"triple_{self._triple_counter}"
                    self._in_memory_triples[triple.id] = triple

                self._outgoing[triple.subject].append(triple)
                self._incoming[triple.object].append(triple)
                self._predicate_index[triple.predicate].append(triple)

            for entity_data in data.get("entities", []):
                entity = Entity(
                    name=entity_data["name"],
                    entity_type=entity_data.get("entity_type", "unknown"),
                    properties=entity_data.get("properties", {}),
                    aliases=entity_data.get("aliases", []),
                    created_at=entity_data.get("created_at", time.time()),
                )
                self._entities[entity.name] = entity
