"""Measure a schematic page and compare rectangular layouts of complete circuit groups.
Python 3.9+. Read one JSON object from a file or stdin. Never modify the input.
"""
import json
import math
import sys
from itertools import combinations

EDGES = ("left", "top", "right", "bottom")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, allowed):
    require(isinstance(obj, dict), "expected an object")
    extra = set(obj).difference(allowed)
    require(not extra, f"unknown fields: {sorted(extra)}")


def rect(value):
    require(isinstance(value, list) and len(value) == 4
            and all(type(n) is int for n in value)
            and min(value[2:]) > 0, "expected [x,y,positive width,positive height] in integer units")
    return value


def edges(r):
    x, y, w, h = r
    return x, y, x + w, y + h


def area(r):
    return r[2] * r[3]


def margins(outer, inner):
    a, b, c, d = edges(outer)
    x, y, u, v = edges(inner)
    return [x - a, y - b, c - u, d - v]


def clearance(a, b):
    """Signed orthogonal clearance. Negative iff the two interiors overlap."""
    x, y, r, s = edges(a)
    u, v, p, q = edges(b)
    return max(x - p, u - r, y - q, v - s)


def envelope(boxes):
    x, y, r, s = zip(*(edges(b) for b in boxes.values()))
    return [min(x), min(y), max(r)-min(x), max(s)-min(y)]


def largest_blank(bounds, obstacles):
    """Exact maximum empty axis-aligned rectangle on the compressed edge grid.
    Sweep horizontal strips. Each column keeps its physical clear height.
    A monotone stack finds the best rectangle ending at the current strip.
    """
    x, y, r, s = edges(bounds)
    cuts_x, cuts_y, spans = {x, r}, {y, s}, []
    for a, b, c, d in map(edges, obstacles):
        a, b, c, d = max(x, a), max(y, b), min(r, c), min(s, d)
        if a < c and b < d:
            cuts_x.update((a, c))
            cuts_y.update((b, d))
            spans.append((a, b, c, d))
    xs, ys = sorted(cuts_x), sorted(cuts_y)
    index = {x: i for i, x in enumerate(xs)}
    heights = [0] * (len(xs)-1)
    best, result = 0, None
    for top, bottom in zip(ys, ys[1:]):
        diff = [0] * len(xs)
        for a, b, c, d in spans:
            if b <= top < d:
                diff[index[a]] += 1
                diff[index[c]] -= 1
        occupied = 0
        for i, h in enumerate(heights):
            occupied += diff[i]
            heights[i] = 0 if occupied else h + bottom - top
        stack = []
        for left, height in zip(xs, heights + [0]):
            start = left
            while stack and stack[-1][1] > height:
                start, h = stack.pop()
                size = (left-start) * h
                if size > best:
                    best, result = size, [start, bottom-h, left-start, h]
            if height and (not stack or stack[-1][1] < height):
                stack.append((start, height))
    return result


def distribute(sizes, extra, step):
    """Apportion surplus in grid units without shrinking a minimum or losing a tick."""
    require(extra >= 0 and extra % step == 0, "invalid geometry for grid step")
    total, partial, prior = sum(sizes), 0, 0
    result = []
    for n in sizes:
        partial += n
        value = ((extra // step * partial * 2 + total) // (2 * total)) * step
        result.append(n + value - prior)
        prior = value
    return result


def compile_grid(plan, sizes, gap, step):
    """Compute minimum track sizes from leaves, then allocate space from the root.
    Each node is (minimum width, minimum height, leaf id or grid data).
    x and y stacks permit nested row and column spans. A short row's last
    cell spans all remaining tracks, without pushing their left edges around.
    """
    seen = set()

    def build(part):
        if isinstance(part, str):
            require(part in sizes and part not in seen, f"unknown or repeated frame {part!r}")
            seen.add(part)
            w, h = sizes[part]
            return ((w+step-1)//step*step, (h+step-1)//step*step, part)
        join = True
        if isinstance(part, dict):
            fields(part, ("x", "y", "independent"))
            axes = set(part).intersection(("x","y"))
            require(len(axes)==1, "choose one stacking axis")
            axis = axes.pop()
            seq = part[axis]
            require(type(part.get("independent",False)) is bool, "invalid independent flag")
            join = not part.get("independent",False)
            require(isinstance(seq, list) and seq, "empty stack")
            part = [seq] if axis == "x" else [[entry] for entry in seq]
        require(isinstance(part, list) and part and all(isinstance(row, list) and row for row in part),
                "expected a grid of non-empty rows")
        rows = [[build(cell) for cell in row] for row in part]
        # Equivalent parallel strips share tracks. A pair of separately declared
        # two-cell rows must not silently reintroduce a staggered middle seam.
        if join and (len(rows)==1 or all(len(row)==1 for row in rows)):
            parts = [node[2] for row in rows for node in row]
            if len(parts)>1 and all(isinstance(v,tuple) for v in parts):
                strips = [v[0] for v in parts]
                if len(rows)==1 and len({len(r) for r in strips})==1 and all(
                        len(row)==1 for strip in strips for row in strip):
                    rows = [[col[i][0] for col in strips] for i in range(len(strips[0]))]
                elif len(rows)>1 and all(len(r)==1 for r in strips) and len({len(r[0]) for r in strips})==1:
                    rows = [r[0] for r in strips]
        count = max(map(len, rows))
        widths = [0] * count
        heights = [max(n[1] for n in row) for row in rows]
        for row in rows:
            for j, (w, h, _) in enumerate(row):
                if j < len(row) - 1 or len(row) == count:
                    widths[j] = max(widths[j], w)
        for row in sorted(rows, key=len, reverse=True):
            j = len(row)-1
            need = row[j][0] - sum(widths[j:]) - gap*(count-len(row))
            if need > 0:
                widths[j:] = distribute(widths[j:], need, step)
        w = sum(widths) + gap*(count-1)
        h = sum(heights) + gap*(len(rows)-1)
        return (w, h, (rows, widths, heights))

    root = build(plan)
    require(seen == set(sizes), f"missing frames {sorted(set(sizes)-seen)}")
    return root


def tile(root, x, y, width, height, gap, step):
    """Return the actual allocation plus the sides meeting at each shared cut."""
    boxes, cuts = {}, []

    def fit(node, x, y, w, h):
        mw, mh, obj = node
        if isinstance(obj, str):
            boxes[obj] = [x, y, w, h]
            return [[obj] for _ in EDGES]
        rows, cw, rh = obj
        widths = distribute(cw, w-mw, step)
        heights = distribute(rh, h-mh, step)
        grid = []
        top = y
        for row, dh in zip(rows, heights):
            left = x
            cells = []
            for j, cell in enumerate(row):
                dw = x+w-left if j == len(row)-1 else widths[j]
                cells.append(fit(cell, left, top, dw, dh))
                left += dw + gap
            grid.append(cells)
            top += dh + gap
        for j in range(1, len(widths)):
            cuts.append((0, [n for row in grid if len(row)>j for n in row[j-1][2]],
                            [n for row in grid if len(row)>j for n in row[j][0]]))
        for upper, lower in zip(grid, grid[1:]):
            cuts.append((1, [n for cell in upper for n in cell[3]], [n for cell in lower for n in cell[1]]))
        return [[n for row in grid for n in row[0][0]], [n for cell in grid[0] for n in cell[1]],
                [n for row in grid for n in row[-1][2]], [n for cell in grid[-1] for n in cell[3]]]

    outside = fit(root, x, y, width, height)
    return boxes, outside, cuts


def audit_grid(boxes, outside, cuts, gap, tol, problems):
    """Independently measure the assigned edges, including outside and inside cuts."""
    coords = {name: edges(box) for name, box in boxes.items()}
    target = edges(envelope(boxes))
    outer, seams, max_edge, max_gap = {}, [], 0, 0
    for side, names in enumerate(outside):
        offsets = {n: coords[n][side]-target[side] for n in names}
        outer[EDGES[side]] = max(map(abs, offsets.values()))
        if outer[EDGES[side]] > tol:
            problems.append(["outer_edge", EDGES[side], offsets])
    for axis, before, after in cuts:
        prior = [coords[n][axis+2] for n in before]
        following = [coords[n][axis] for n in after]
        delta = max(max(prior)-min(prior), max(following)-min(following))
        # Misaligned tracks can still have correct gaps. A clearance exists
        # only where a pair of edges faces over a positive projection length.
        t = 1-axis
        facing = [[a,b,coords[b][axis]-coords[a][axis+2]] for a in before for b in after
                  if min(coords[a][t+2],coords[b][t+2]) > max(coords[a][t],coords[b][t])]
        max_edge = max(delta, max_edge)
        if facing:
            spans = [item[2] for item in facing]
            lo, hi = min(spans), max(spans)
            dev = max(abs(lo-gap), abs(hi-gap))
            if max_gap is not None:
                max_gap = max(dev, max_gap)
            if dev > tol:
                problems.append(["unequal_gap", "xy"[axis], before, after, lo, hi, gap])
        else:
            problems.append(["no_facing_edge", "xy"[axis], before, after])
            max_gap = dev = None
        seams.append(dict(axis="xy"[axis], before=before, after=after,
                          edge_delta=delta, facing=facing,
                          gap_range=[lo,hi] if facing else None, gap_error=dev))
        if delta > tol:
            problems.append(["inner_edge", "xy"[axis], before, after, delta])
    return dict(outer=outer, max_outer=max(outer.values()), max_inside=max_edge,
                max_gap_error=max_gap, seams=seams)


def content_input(page):
    """Author-supplied groups may move only as a unit. Never infer wire breaks."""
    boxes, content = page["boxes"], page.get("content", {})
    fields(content, boxes)
    result = {}
    for name, entry in content.items():
        fields(entry, ("inner", "used", "bands", "clusters", "center_bands"))
        inner, used = rect(entry.get("inner")), rect(entry.get("used"))
        require(min(margins(boxes[name], inner)) >= 0, f"inner area outside {name}")
        axis, groups = None, [used]
        if "bands" in entry:
            bands = entry["bands"]
            fields(bands, ("x", "y"))
            require(len(bands) == 1, "one bands axis required")
            axis_name, groups = next(iter(bands.items()))
            axis = "xy".index(axis_name)
            require(isinstance(groups, list) and len(groups) > 1, "expected at least two independent bands")
            for r in groups:
                rect(r)
            require(envelope(dict(enumerate(groups))) == used, f"bands do not cover used envelope in {name}")
            require(all(a[axis]+a[axis+2] <= b[axis] for a,b in zip(groups,groups[1:])),
                    f"unordered or intersecting bands in {name}")
        center = entry.get("center_bands",False)
        require(type(center) is bool and (not center or axis is not None), "center_bands requires bands")
        cluster = None
        if "clusters" in entry:
            require(axis is None, "choose bands or clusters, never both")
            c = entry["clusters"]
            fields(c, ("boxes","plan","gap","captions"))
            require({"boxes","plan","gap"}<=set(c), "clusters require boxes, plan, gap")
            parts = c["boxes"]
            require(isinstance(parts,dict) and parts and all(isinstance(n,str) and n.strip() for n in parts),
                    "clusters require named boxes")
            groups = [rect(b) for b in parts.values()]
            require(envelope(parts)==used and all(clearance(a,b)>=0 for a,b in combinations(groups,2)),
                    "invalid cluster envelopes")
            gap, step = c["gap"], page.get("step",1)
            require(type(gap) is int and gap>=0 and gap%step==0, "invalid cluster gap")
            footprints = {k:[r[i+2]+(r[i]-boxes[name][i])%step for i in (0,1)] for k,r in parts.items()}
            captions = c.get("captions",{})
            fields(captions,parts)
            used_bodies = set()
            for label, host in captions.items():
                require(isinstance(host,str) and host in parts and host not in captions and host not in used_bodies,
                        "a caption needs one unique host")
                used_bodies.add(host)
                lw, lh = footprints.pop(label)
                footprints[host][0] = max(lw, footprints[host][0])
                footprints[host][1] += (lh+step-1)//step*step+gap
            cluster = (compile_grid(c["plan"],footprints,gap,step),
                       list(parts),gap,captions)
        result[name] = inner, used, axis, groups, cluster, center
    return result


def band_offsets(groups, axis, pads, extra):
    """Fill narrow gaps first, keeping existing branch separations as minima.
    Solve for a common level, then round cumulative shifts to the grid once.
    """
    gaps = [b[axis]-a[axis]-a[axis+2] for a,b in zip(groups,groups[1:])]
    free = sum(gaps)+pads[axis]+pads[axis+2]+extra
    count = len(gaps)+2
    for n in sorted(gaps, reverse=True):
        if n*count <= free:
            break
        free -= n
        count -= 1
    offset = free-count*pads[axis]
    result = [offset/count]
    for n in gaps:
        offset += max(0,free-count*n)
        result.append(offset/count)
    return result


def arrange_content(name, source, dest, item, step, move, problems):
    """Keep title/footer clearances; only translate intact, explicitly separable groups."""
    inner, used, axis, groups, cluster, center = item
    dx, dy = dest[0]-source[0], dest[1]-source[1]
    growth = [dest[i+2]-source[i+2] for i in range(2)]
    space = [inner[0]+dx, inner[1]+dy, inner[2]+growth[0], inner[3]+growth[1]]
    pads = margins(inner, used)
    if min(pads) < 0:
        problems.append(["content_overflow", name, pads])
    cells, names = None, None
    if move and cluster:
        root, names, gap, captions = cluster
        # Snap the usable origin inward so a translation preserves the source grid.
        first = source[:2]
        origin = [space[i]+(first[i]-space[i])%step for i in (0,1)]
        room = [(space[i]+space[i+2]-origin[i])//step*step for i in (0,1)]
        if any(root[i]>room[i] for i in (0,1)):
            problems.append(["clusters_too_large",name,list(root[:2]),room])
            return dict(inner=space, moves=None)
        cells,_,_ = tile(root,*origin,*room,gap,step)
        for label,host in captions.items():
            x,y,w,h = cells[host]
            def occupied_height(key):
                r = groups[names.index(key)]
                return (r[3]+(r[1]-y)%step+step-1)//step*step
            lh, bh = occupied_height(label), occupied_height(host)
            y += ((h-lh-gap-bh)//(2*step))*step
            cells[label] = [x,y,w,lh]
            cells[host] = [x,y+lh+gap,w,bh]
    if min(space[2:]) < 1 or (not cells and any(used[i+2] > space[i+2] for i in (0,1))):
        problems.append(["content_overflow", name])
        return dict(inner=space, moves=None)
    offsets = (band_offsets(groups,axis,pads,growth[axis])
               if move and axis is not None and growth[axis]>0 and min(pads)>=0 else None)
    moves, final = [], {}
    for j, group in enumerate(groups):
        shift = [dx,dy]
        if cells:
            cell = cells[names[j]]
            for i in (0,1):
                lo = cell[i]-group[i]
                hi = lo+cell[i+2]-group[i+2]
                a, b = -((-lo)//step), hi//step
                if a>b:
                    problems.append(["cluster_off_grid",name,names[j]])
                else:
                    shift[i] = min(b,max(a,round((lo+hi)/(2*step))))*step
        elif move:
            for i in range(2):
                extra = growth[i]
                ideal = offsets[j] if i == axis and offsets else (pads[i+2]-pads[i]+extra)/2
                low = -pads[i]
                high = pads[i+2]+extra
                if center and i!=axis:
                    low = inner[i]-group[i]
                    high = low+space[i+2]-group[i+2]
                    ideal = (low+high)/2
                a, b = -((-low)//step), high//step
                if a > b:
                    problems.append(["content_off_grid", name])
                else:
                    shift[i] += min(b, max(a, round(ideal/step))) * step
        moved = [group[0]+shift[0], group[1]+shift[1], *group[2:]]
        final[j] = moved
        moves.append(dict(group=cluster[1][j] if cluster else j, source=group, offset=shift, dest=moved))
    if any(clearance(a,b)<0 for a,b in combinations(final.values(),2)):
        problems.append(["group_overlap",name])
    occupied = envelope(final)
    remaining = margins(space, occupied)
    if min(remaining) < 0:
        problems.append(["content_overflow", name, remaining])
    hole = largest_blank(space, final.values())
    return dict(inner=space, used=occupied, margins=remaining,
                envelope_fraction=area(occupied)/area(space), group_fraction=sum(map(area,groups))/area(space),
                blank_fraction=(area(hole) if hole else 0)/area(space), moves=moves)


def members(names, boxes):
    require(isinstance(names, list) and all(isinstance(n, str) and n in boxes for n in names)
            and len(set(names)) == len(names), f"unknown or repeated frame in {names!r}")
    return names


def measure(page, boxes, sizes, content, layout=None, move=False):
    body = envelope(boxes)
    bounds, reserves = page.get("bounds", body), page.get("reserved", [])
    gap, tol = page.get("gap"), page.get("tolerance", 0)
    step = page.get("step", 1)
    problems, alignments, expansions = [], [], {}
    min_gap = None
    for name, box in boxes.items():
        if min(margins(bounds, box)) < 0:
            problems.append(["out_of_bounds", name])
        if name in page.get("locked", []) and box != page["boxes"][name]:
            problems.append(["locked", name])
        w, h = sizes[name]
        if w > box[2] or h > box[3]:
            problems.append(["below_minimum", name])
        expansions[name] = (area(box)-w*h)/(w*h)
        for i, r in enumerate(reserves):
            if clearance(box, r) < 0:
                problems.append(["reserved", name, i])
    for a, b in combinations(boxes, 2):
        dist = clearance(boxes[a], boxes[b])
        min_gap = dist if min_gap is None else min(min_gap, dist)
        if dist < 0:
            problems.append(["overlap", a, b])
        elif gap is not None and dist < gap-tol:
            problems.append(["gap", a, b, dist, gap])
    for side, groups in page.get("align", {}).items():
        require(isinstance(groups, list), "alignment groups must be a list")
        for group in groups:
            require(len(members(group, boxes)) >= 2, "an alignment needs at least two frames")
            values = [edges(boxes[n])[EDGES.index(side)] for n in group]
            delta = max(values) - min(values)
            alignments.append(dict(edge=side, frames=group, values=values, delta=delta))
            if delta > tol:
                problems.append(["misaligned", side, group, delta])
    structure = audit_grid(boxes, *layout, gap, tol, problems) if layout else None
    usable = area(bounds) - sum(map(area, reserves))
    require(usable > 0, "no usable area")
    applicable = len(boxes) > 1 or "bounds" in page
    obstacles = [*boxes.values(), *reserves]
    empty = largest_blank(bounds, obstacles) if applicable else None
    fraction = ((area(empty) if empty else 0)/usable) if applicable else None
    # Compare at the original minimum envelope as well; filling frames cannot erase this metric.
    baseline = [[x+(w-sizes[k][0])//2, y+(h-sizes[k][1])//2, *sizes[k]]
                for k,(x,y,w,h) in boxes.items()]
    empty_min = largest_blank(bounds, baseline+reserves) if applicable else None
    reference = ((area(empty_min) if empty_min else 0)/usable) if applicable else None
    internal = {k:arrange_content(k,page["boxes"][k],boxes[k],item,step,
                                 move and k not in page.get("locked", []),problems) for k,item in content.items()}
    expanded = [k for k,n in expansions.items() if n > page.get("growth_limit", 0.30)]
    limit = page.get("threshold", 0.20)
    inner_review = [k for k,v in internal.items() if v.get("blank_fraction",0)>limit]
    not_neighbors = []
    for a,b in page.get("neighbors", []):
        x,y,r,s = edges(boxes[a])
        i,j,u,v = edges(boxes[b])
        if not ((min(r,u) > max(i,x) or min(s,v) > max(j,y)) and
                abs(clearance(boxes[a],boxes[b])-gap) <= tol):
            not_neighbors.append([a,b])
    return dict(body=body, body_area=area(body), usable_area=usable, min_gap=min_gap,
                alignments=alignments, grid=structure, violations=problems,
                largest_blank=empty, blank_fraction=fraction, minimum_blank_fraction=reference,
                review_blank=max(fraction or 0, reference or 0)>limit, growth=expansions,
                review_growth=expanded, review_inner=inner_review, separated_neighbors=not_neighbors,
                content=internal, missing_content=[k for k in boxes if k not in content])


def proposals(order):
    """Maintain input order. Include distinct master/side and full-width compositions."""
    n = len(order)
    if n < 2:
        return
    for k in range(1,n+1):
        yield f"grid-{k}", [order[i:i+k] for i in range(0,n,k)]
    if n < 3:
        return
    # Subdivide the reading path only, never permute the circuit's signal order.
    for split in sorted({1,n-1,n//2}):
        a,b = order[:split], order[split:]
        yield f"side-{split}", {"x":[{"y":a},{"y":b}]}
        yield f"band-{split}", {"y":[{"x":a},{"x":b}]}
        yield f"right-{split}", {"x":[{"x":a},{"y":b}]}


def candidate_rank(info, viewport):
    # This orders geometries for review. No electrical or readability verdict is possible here.
    w, h = info["body"][2:]
    fit = max(w/viewport[0], h/viewport[1]) if viewport else 0
    return (len(info["separated_neighbors"]), fit, len(info["review_growth"]),
            len(info["review_inner"]), int(info["review_blank"]), info["body_area"],
            max(info["growth"].values()), info["movement"])


def size(v, name):
    require(isinstance(v, list) and len(v)==2 and all(type(n) is int and n>0 for n in v),
            f"{name} must be [positive width, positive height]")
    return v


def compare_pins(inputs):
    """Optional comparison of two normalized endpoint extracts, independent of geometry."""
    if inputs is None:
        return {"status":"unverified"}
    fields(inputs, ("before","readback"))
    if set(inputs) != {"before","readback"}:
        return {"status":"unverified"}

    def table(items):
        require(isinstance(items,list) and items, "missing endpoint records")
        result = {}
        for row in items:
            require(isinstance(row,list) and len(row)==6, "expected [ref,pin,scope,net,pads,nc]")
            ref,pin,scope,net,pads,nc = row
            require(all(isinstance(k,str) and k.strip()==k for k in row[:4]) and ref and pin,
                    "supply unambiguous ref, pin, scope and net strings")
            require(type(nc) is bool and not (nc and net) and (not net or scope),
                    "invalid NC or missing net scope")
            require(isinstance(pads,list) and all(isinstance(p,str) and p.strip() for p in pads),
                    "pads must be a list of pad strings")
            require((ref,pin) not in result, f"duplicate endpoint {ref}.{pin}")
            result[ref,pin] = [scope,net,sorted(pads),nc]
        return result

    a,b = table(inputs["before"]),table(inputs["readback"])
    changes = [dict(ref=k[0],pin=k[1],before=a.get(k),readback=b.get(k))
               for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)]
    return dict(status="changed" if changes else "same_records",
                before_count=len(a),readback_count=len(b),changes=changes)


def analyze(page):
    fields(page, ("id", "boxes", "bounds", "reserved", "locked", "gap", "align", "content", "step",
                  "origin", "threshold", "tolerance", "plans", "order", "layout", "minimum",
                  "growth_limit", "neighbors", "viewport", "target", "connectivity"))
    boxes = page.get("boxes")
    require(isinstance(boxes, dict) and boxes, "missing boxes")
    for name, box in boxes.items():
        require(isinstance(name,str) and name.strip(), "invalid frame name")
        rect(box)
    members(page.get("locked", []), boxes)
    fields(page.get("align", {}), EDGES)
    minimum = page.get("minimum", {})
    fields(minimum, boxes)
    sizes = {k:size(minimum.get(k,b[2:]), k) for k,b in boxes.items()}
    for key in ("gap","tolerance"):
        val = page.get(key,0)
        require(type(val) is int and val >= 0,f"{key} must be a nonnegative integer")
    step, gap = page.get("step",1), page.get("gap")
    require(type(step) is int and step>0 and (gap or 0)%step == 0, "gap must be a multiple of step")
    limit = page.get("threshold",0.20)
    growth = page.get("growth_limit",0.30)
    require(type(limit) in (int,float) and 0<=limit<=1, "invalid threshold")
    require(type(growth) in (int,float) and math.isfinite(growth) and growth>=0, "invalid growth limit")
    reserved = page.get("reserved",[])
    require(isinstance(reserved,list), "reserved must be a list")
    if "bounds" in page:
        rect(page["bounds"])
    require(not reserved or "bounds" in page, "reserved regions require fixed bounds")
    for i,box in enumerate(reserved):
        require(min(margins(page["bounds"],rect(box))) >= 0
                and all(clearance(box,r)>=0 for r in reserved[:i]), "invalid or overlapping reservation")
    neighbors = page.get("neighbors",[])
    require(isinstance(neighbors,list), "neighbors must be a list of pairs")
    for pair in neighbors:
        require(len(members(pair,boxes))==2,"expected a pair of neighboring frames")
    viewport = size(page["viewport"],"viewport") if "viewport" in page else page.get("bounds",envelope(boxes))[2:]
    target = size(page["target"],"target") if "target" in page else None
    require(not target or all(n%step==0 for n in target), "target must fit the grid")
    plans = page.get("plans",{})
    require(isinstance(plans,dict), "plans must be an object")
    requests = list(plans.items())
    if "order" in page:
        order = members(page["order"],boxes)
        require(set(order)==set(boxes),"order must contain every frame")
        for key, plan in proposals(order):
            require(key not in plans,f"duplicate plan {key}")
            requests.append((key, plan))
    require(gap is not None or not (requests or neighbors or "layout" in page),
            "declare gap for grid verification or placement")
    content = content_input(page)
    layout = None
    if "layout" in page:
        grid = compile_grid(page["layout"], sizes, gap, step)
        _, outside, cuts = tile(grid,0,0,grid[0],grid[1],gap,step)
        layout = (outside,cuts)
    actual = measure(page,boxes,sizes,content,layout)
    origin = page.get("origin", page.get("bounds",actual["body"])[:2])
    require(isinstance(origin,list) and len(origin)==2 and all(type(n) is int for n in origin),
            "origin must be [x,y]")
    candidates, known, ranked, duplicates = {}, {}, [], {}
    for label,plan in requests:
        root = compile_grid(plan,sizes,gap,step)
        w,h = root[:2]
        if target:
            w,h = max(w,target[0]),max(h,target[1])
        out, outside, cuts = tile(root,*origin,w,h,gap,step)
        identity = tuple(tuple(out[n]) for n in boxes)
        if identity in known and label not in plans:
            duplicates[label] = known[identity]
            continue
        info = measure(page,out,sizes,content,(outside,cuts),True)
        if target and [w,h] != target:
            info["violations"].append(["target_too_small",[w,h],target])
        info["boxes"], info["plan"] = out, plan
        info["body_area_change"] = info["body_area"]/actual["body_area"]-1
        info["movement"] = sum(abs(out[n][j]-boxes[n][j]) for n in boxes for j in (0,1))
        candidates[label] = info
        if identity not in known and not info["violations"]:
            ranked.append(label)
        known.setdefault(identity,label)
    ranked.sort(key=lambda label: candidate_rank(candidates[label],viewport))
    return dict(id=page.get("id"),scope="frame_geometry_only",basis="fixed" if "bounds" in page else "adaptive",
                threshold=limit, growth_limit=growth, minimum=sizes, actual=actual, trials=candidates,
                connectivity=compare_pins(page.get("connectivity")),
                duplicates=duplicates, viewport=viewport, geometric_order=ranked,
                fewer_than_three=len(ranked)<3 if requests else None)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate key {key!r}")
        result[key] = value
    return result


def main():
    try:
        require(len(sys.argv) <= 2, "usage: python layout_check.py [page.json|-]")
        if len(sys.argv) == 1 or sys.argv[1] == "-":
            raw = sys.stdin.buffer.read()
        else:
            with open(sys.argv[1], "rb") as src:
                raw = src.read()
        report = analyze(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique))
        sys.stdout.buffer.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        print(f"layout_check: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
