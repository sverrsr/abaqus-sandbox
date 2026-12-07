# -*- coding: utf-8 -*-
"""Example 3 - Drop test: an axisymmetric cylinder hits a rigid floor
(Abaqus/Explicit with contact).

A different model with different sets than the cantilever, to show that
the export and the plotting need no changes: whatever sets you request
history on become the curve names.

In Abaqus/CAE:  File > Run Script... > models/drop_test.py
From a terminal in the repository root:
    abaqus cae noGUI=models/drop_test.py -- --run

Model      steel cylinder, radius 10 mm, height 20 mm (CAX4R, 1 mm elements),
           0.1 mm above an analytical rigid floor, initial velocity 5 m/s down
History    FLOOR_RP  reference point of the floor   RF2  (impact force)
           BOTTOM    node on the axis, bottom face   U2, V2
           TOP       node on the axis, top face      U2, V2
           CORE      element at the centre           S22, MISES
           MODEL     whole model                     ALLKE, ALLIE, ALLWK, ETOTAL
Units      mm, N, s, MPa, tonne/mm^3
"""
from abaqus import *
from abaqusConstants import *
from caeModules import *
import mesh

import inspect
import os
import sys

HERE = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
sys.path.insert(0, os.path.dirname(HERE))
from abqhist import cae  # noqa: E402

R, H = 10.0, 20.0           # cylinder radius and height [mm]
GAP = 0.1                   # initial distance to the floor [mm]
SEED = 1.0                  # element size [mm]
V0 = 5000.0                 # impact velocity [mm/s] = 5 m/s
DURATION = 6e-5             # [s]: contact lasts ~2H/c = 8 us, then rebound
POINTS = 600
E, NU, RHO = 210000.0, 0.3, 7.85e-9

CASES = [  # job/model name, impact velocity [mm/s]
    ('Drop-V5', 5000.0),
    ('Drop-V10', 10000.0),
]


def build(name, v0=V0):
    if name in mdb.models:
        del mdb.models[name]
    m = mdb.Model(name=name, description='Drop test, v0=%g mm/s' % v0)

    # Deformable cylinder (axisymmetric: x = radius, y = axis)
    sk = m.ConstrainedSketch(name='cyl', sheetSize=4 * H)
    sk.ConstructionLine(point1=(0.0, -H), point2=(0.0, H))
    sk.rectangle(point1=(0.0, GAP), point2=(R, GAP + H))
    cyl = m.Part(name='CYLINDER', dimensionality=AXISYMMETRIC, type=DEFORMABLE_BODY)
    cyl.BaseShell(sketch=sk)
    mat = m.Material(name='STEEL')
    mat.Elastic(table=((E, NU),))
    mat.Density(table=((RHO,),))
    m.HomogeneousSolidSection(name='SECTION', material='STEEL')
    cyl.SectionAssignment(region=cyl.Set(name='ALL', faces=cyl.faces[:]), sectionName='SECTION')
    cyl.Set(name='AXIS', edges=cyl.edges.findAt(((0.0, GAP + H / 2, 0.0),)))
    cyl.Set(name='BOTTOM', vertices=cyl.vertices.findAt(((0.0, GAP, 0.0),)))
    cyl.Set(name='TOP', vertices=cyl.vertices.findAt(((0.0, GAP + H, 0.0),)))
    cyl.Surface(name='BASE', side1Edges=cyl.edges.findAt(((R / 2, GAP, 0.0),)))

    cyl.setMeshControls(regions=cyl.faces[:], elemShape=QUAD, technique=STRUCTURED)
    cyl.setElementType(regions=(cyl.faces[:],), elemTypes=(
        mesh.ElemType(elemCode=CAX4R, elemLibrary=EXPLICIT, hourglassControl=ENHANCED),))
    cyl.seedPart(size=SEED, deviationFactor=0.1, minSizeFactor=0.1)
    cyl.generateMesh()
    tol = 1e-3 * SEED
    yc = GAP + H / 2
    cyl.Set(name='CORE', elements=cyl.elements.getByBoundingBox(
        xMin=-tol, xMax=SEED + tol, yMin=yc - tol, yMax=yc + SEED + tol, zMin=-tol, zMax=tol))

    # Analytical rigid floor along y = 0 with a reference point
    sk = m.ConstrainedSketch(name='floor', sheetSize=4 * H)
    sk.ConstructionLine(point1=(0.0, -H), point2=(0.0, H))
    sk.Line(point1=(0.0, 0.0), point2=(2 * R, 0.0))  # left-to-right: normal points up (+y)
    floor = m.Part(name='FLOOR', dimensionality=AXISYMMETRIC, type=ANALYTIC_RIGID_SURFACE)
    floor.AnalyticRigidSurf2DPlanar(sketch=sk)
    rp = floor.ReferencePoint(point=(0.0, 0.0, 0.0))
    floor.Set(name='FLOOR_RP', referencePoints=(floor.referencePoints[rp.id],))
    floor.Surface(name='TOP', side1Edges=floor.edges[:])

    a = m.rootAssembly
    a.DatumCsysByDefault(CARTESIAN)
    ci = a.Instance(name='CYLINDER-1', part=cyl, dependent=ON)
    fi = a.Instance(name='FLOOR-1', part=floor, dependent=ON)

    m.ExplicitDynamicsStep(name='Impact', previous='Initial', nlgeom=ON, timePeriod=DURATION)
    m.EncastreBC(name='FLOOR_FIXED', createStepName='Initial', region=fi.sets['FLOOR_RP'])
    m.XsymmBC(name='AXIS', createStepName='Initial', region=ci.sets['AXIS'])
    m.Velocity(name='V0', region=ci.sets['ALL'], velocity1=0.0, velocity2=-v0,
               velocity3=0.0, omega=0.0)

    m.ContactProperty('HARD')
    m.interactionProperties['HARD'].NormalBehavior(pressureOverclosure=HARD)
    cae.contact_pair(m, 'IMPACT', main=fi.surfaces['TOP'], secondary=ci.surfaces['BASE'],
                     prop='HARD')

    cae.request_history(m, 'Impact', {
        'FLOOR_RP': ('RF2',),
        'BOTTOM': ('U2', 'V2'),
        'TOP': ('U2', 'V2'),
        'CORE': ('S22', 'MISES'),
        'MODEL': ('ALLKE', 'ALLIE', 'ALLWK', 'ETOTAL'),
    }, points=POINTS)

    if name in mdb.jobs:
        del mdb.jobs[name]
    return mdb.Job(name=name, model=name, description=m.description)


def main(argv):
    cae.use_job_folder()
    jobs = [build(*case) for case in CASES]
    if 'Model-1' in mdb.models and len(mdb.models['Model-1'].parts) == 0:
        del mdb.models['Model-1']
    if '--run' in argv:
        cae.run(jobs)
    elif '--write' in argv:
        cae.write_inputs(jobs)
    if '--run' in argv or '--write' in argv:
        mdb.saveAs(pathName=os.path.join(cae.JOBS, 'drop_test.cae'))
    print('[abqhist] built %d models in %s' % (len(jobs), cae.JOBS))


if __name__ == '__main__':
    main(sys.argv)
