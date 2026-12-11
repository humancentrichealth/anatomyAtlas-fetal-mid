# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Editable native loft stations for the fetal circulation reference."""
from math import atan2, cos, exp, hypot, pi, sin

MM = 0.001


def polar(stations, axis, sculpt=None, points=48):
    """Build positively oriented rings around the axis of the station list."""
    rings = []
    for ordinal, (u, v, w, radius_v, radius_w) in enumerate(stations):
        ring = []
        for j in range(points):
            angle = j * 2 * pi / points
            gain = sculpt(ordinal, angle) if sculpt else 1
            a = v + radius_v * gain * cos(angle)
            b = w + radius_w * gain * sin(angle)
            xyz = (u, a, b) if axis == "x" else (a, u, -b)
            ring.append([n * MM for n in xyz])
        rings.append(ring)
    return rings


def y_profile(stations, sculpt=None):
    return polar([(y,x,-z,rx,rz) for y,x,z,rx,rz in stations], "y", sculpt)


def heart_outline(i, theta):
    """Maintain an asymmetric apex and separate anterior ventricular relief."""
    strength = (0.03, .04, .09, .14, .17, .11, .13, .16, .13, .05, .02)[i]
    return 1 + strength * (.48*cos(2*theta+.6) - .45*cos(3*theta-.5) + .37*cos(theta-.4))


def flap(i, theta):
    """Crescentic superior/anterior notch projects an oblique primum flap into LA."""
    extent = (0,0,0,.06,.22,.46,.42,.29,.11,0,0,0)[i]
    angular = atan2(sin(theta-.25),cos(theta-.25))
    return 1 - extent * exp(-(angular/.87)**2)


def vessel(stations, points=48):
    """Loft planar great vessels using the local tangent and shared binormal."""
    rings = []
    for i, (x,y,z,radius,ratio) in enumerate(stations):
        a, b = stations[max(0,i-1)], stations[min(len(stations)-1,i+1)]
        dy, dz = b[1]-a[1], b[2]-a[2]
        tangent = hypot(dy,dz)
        ring=[]
        for j in range(points):
            theta = j * 2*pi/points
            ra, rb = radius*cos(theta), radius*ratio*sin(theta)
            xyz = (x+ra,y+rb*dz/tangent,z-rb*dy/tangent)
            ring.append([n*MM for n in xyz])
        rings.append(ring)
    return rings


def shapes():
    outline = y_profile([
        (-33,12,1,1.3,1.7),(-31,11,1,4.8,5.1),(-27,8,0,9.6,8.5),
        (-21,5,0,14.7,11),(-13,3,0,18.7,14),(-6,2,0,20.6,14.3),
        (0,2,0,21.9,13.9),(7,2,0,22.1,14.1),(13,2,0,20.1,12.7),
        (18,1,0,14.4,9.2),(20,1,0,7,4.6),
    ], heart_outline)
    atrial = polar([
        (-16.1,7.2,1.6,1.1,1.3),(-14,7.5,.7,4.8,4.9),(-10,7.4,.5,5.8,6.2),
        (-6.4,7.0,.7,5.4,5.9),(-3.7,7,1.8,4.9,4.2),(-.8,6,2.6,4.0,4.05),
        (1.6,5.8,2.7,3.9,4.3),(4.1,6.1,2.1,4.7,5.3),(7.3,7.1,.8,5.4,7.0),
        (11,7.8,-.1,5.8,7.0),(15.4,7.4,-.2,4.6,5.4),(18.1,6.6,0,1.1,1.4),
    ], "x", flap)
    right_ventricle = y_profile([
        (-21,-4.9,.6,1.1,1.65),(-17,-5.8,.5,2.8,4.0),
        (-12,-7.0,.5,4.3,5.25),(-7.5,-8.5,.7,5.0,5.7),
        (-4.4,-8.8,1.0,4.6,5.15),(-2.25,-8.1,2,2.7,3.45),
    ])
    left_ventricle = y_profile([
        (-28,11.8,1,1.35,1.85),(-25,11,1,3.1,3.9),(-20,10.2,0,4.4,5.3),
        (-14,10.0,-.2,5.4,7),(-8.5,10.1,-.6,5.8,7.4),
        (-4.6,10.9,-.5,4.7,5.3),(-2.4,11.2,-.4,2.9,3.1),
    ])
    # Sagittal arch between pulmonary trunk and descending aortic isthmus.
    da_stations = [
        (24,14.4,12.6,3.4,1),(24,18.0,12.7,3.45,1),(24,22.4,12.8,3.60,1),
        (20.8,28,12.4,3.25,1),(22.6,33.0,9.8,3.1,1),(23.5,37.0,4.6,3.05,1),
        (24,38.0,-2.2,3.15,1),(24,35.3,-8.7,3.4,1),(24,29.1,-13.9,3.85,1),
        (28.0,23.0,-16.2,3.95,1),(28.3,16.6,-17.4,4.05,1),
    ]
    da_wall_stations = [
        (24,12.2,12.6,5.8,1),(24,18.0,12.7,5.8,1),(25.4,26.8,12.6,8.9,.78),
        (21.3,31.8,10.4,5.5,1),(22.6,34.9,9.0,5.35,1),(23.5,37.0,4.6,5.3,1),
        (24,38.0,-2.2,5.4,1),(24,35.3,-8.7,5.65,1),(23.7,24.8,-15.7,9.1,.68),
        (28.2,20.4,-16.7,6.25,1),(28.3,14.3,-17.8,6.3,1),
    ]
    da_inner = vessel(da_stations)
    da_outer = vessel(da_wall_stations)
    # Hepatic tissue encloses the umbilical, ductus venosus and caval vestibule cast.
    liver = y_profile([
        (-62,10,-10,2,1.8),(-59,11,-10,10,7),(-54,12,-12,17,12),(-48,12,-14,19.8,15),
        (-43,11,-15,20.6,14),(-37.8,10,-18,18.0,12),
        (-33,10,-20,13.8,9),(-29,11,-21,5.2,4.4),
    ], lambda i,t: 1 + (.05 if i < 2 else .12)*cos(3*t+.6))
    dv = vessel([
        (11,-56.6,-9.0,3.4,.96),(11,-53.2,-10.4,3.65,1),
        (11,-49.2,-12.9,4.3,1),(11,-45.7,-15.6,3.35,.97),
        (11,-42.4,-17.8,2.55,1),(11,-38.8,-19.5,2.72,1),
        (11,-35.4,-22.0,3.08,1),(11,-32.1,-22.8,3.15,1),
    ])
    bodies = {
        "epicardium": outline, "atrial_cast": atrial,
        "right_ventricular_cast": right_ventricle, "left_ventricular_cast": left_ventricle,
        "hepatic_tissue": liver,
    }

    da_cast_junctions = (
        (2, True, ((31.9,28.8,12.5,2.0),(34.5,34.9,12.1,1.75))),
        (8, False, ((16.7,23.3,-15.2,2.15),(14.4,17.2,-17.8,2.15))),
    )
    da_wall_junctions = (
        (2, True, ((34.0,32.1,12.5,4.25),(36.8,39.0,12.0,4.25))),
        (8, False, ((14.0,19.9,-16.1,5.45),(12.0,14.0,-17.9,4.85))),
    )
    dv_junctions = (
        (3, False, ((6.8,-42.4,-15.0,1.8),(3.7,-39.6,-13.7,1.6))),
    )
    assembled = {
        "ductal_cast": branches(da_inner, da_cast_junctions),
        "ductal_wall": branches(da_outer, da_wall_junctions),
        "venous_cast": branches(dv, dv_junctions),
    }
    for key in ("ductal_cast","ductal_wall"):
        assembled[key] = [([[tuple((x+.003,y,z)) for x,y,z in ring] for ring in rings],samples)
                          for rings,samples in assembled[key]]
    return bodies, assembled



def split_ring(ring):
    """Divide a parent ring into oriented daughter sockets sharing a diameter."""
    i, j = len(ring)//4, 3*len(ring)//4
    a, b = ring[i], ring[j]
    seam = [[(1-f)*x + f*y for x,y in zip(a,b)]
            for f in (k/24 for k in range(1,24))]
    return ring[i:j+1] + seam[::-1], ring[j:] + ring[:i+1] + seam


def centre(ring):
    return tuple(sum(p[i] for p in ring)/len(ring) for i in range(3))


def normal_basis(first, second):
    dy, dz = second[1]-first[1], second[2]-first[2]
    length = hypot(dy,dz)
    return dz/length, -dy/length


def angles(ring, basis):
    mid = centre(ring)
    return [atan2((p[1]-mid[1])*basis[0] + (p[2]-mid[2])*basis[1], p[0]-mid[0]) for p in ring]


def rounded(point, theta, basis, radius_mm):
    ry, rz = basis
    radius = radius_mm * MM
    return [point[0] + radius*cos(theta), point[1] + radius*sin(theta)*ry, point[2] + radius*sin(theta)*rz]


def redistribute(ring, theta, basis):
    """Re-sample an existing circle at the asymmetric angles of the weld socket."""
    mid = centre(ring)
    angle_samples = angles(ring, basis)
    ordered = sorted(zip(angle_samples, ring))
    expanded = [(ordered[-1][0]-2*pi,ordered[-1][1]),*ordered,(ordered[0][0]+2*pi,ordered[0][1])]
    result=[]
    for raw in theta:
        sample=atan2(sin(raw),cos(raw))
        for (lo,p),(hi,q) in zip(expanded, expanded[1:]):
            if lo <= sample <= hi:
                fraction = (sample-lo)/(hi-lo)
                result.append([(1-fraction)*x+fraction*y for x,y in zip(p,q)])
                break
    return result


def ring_cap(ring, first):
    pole = [centre(ring)] * len(ring)
    return [pole,ring] if first else [ring,pole]


def branches(rings, forks):
    """Generate native loft patches for a capped, branched cutter."""
    parts=[]
    active=rings
    parts.append((ring_cap(active[0],True),1))
    for index, positive, spur in forks:
        start = max((prior for prior,_,_ in forks if prior<index), default=0)
        parts.append((active[start:index+1],2))
        fork_ring=active[index]
        phase = max(range(len(fork_ring)), key=lambda j: fork_ring[j][0])
        aligned = fork_ring[phase:] + fork_ring[:phase]
        negative_ring, positive_ring = split_ring(aligned)
        branch_slot, main_slot = (positive_ring,negative_ring) if positive else (negative_ring,positive_ring)
        flow = normal_basis(centre(active[index-1]),centre(active[index+1]))
        branch_theta = angles(branch_slot,flow)
        spur_rings = [branch_slot]
        for x,y,z,radius in spur:
            spur_rings.append([rounded((x*MM,y*MM,z*MM),theta,flow,radius) for theta in branch_theta])
        parts.extend(((spur_rings,2),(ring_cap(spur_rings[-1],False),1)))
        main_theta = angles(main_slot,flow)
        next_rings = [main_slot]
        for following in range(index+1,len(active)):
            basis=normal_basis(centre(active[following-1]),centre(active[min(following+1,len(active)-1)]))
            # Ease from the seam's angular density to uniform points before the next junction.
            uniform = [main_theta[0] + j*2*pi/len(main_theta) for j in range(len(main_theta))]
            factor = min(1,(following-index)/3)
            phase = [theta + factor*atan2(sin(u-theta),cos(u-theta)) for theta,u in zip(main_theta,uniform)]
            next_rings.append(redistribute(active[following],phase,basis))
        active = [None]*index + next_rings
    last = forks[-1][0]
    parts.extend(((active[last:],2),(ring_cap(active[-1],False),1)))
    return parts
