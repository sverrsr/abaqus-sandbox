# -*- coding: utf-8 -*-
"""Example 1 - Cantilever: the same beam in Standard (static and implicit
dynamic) and in Explicit, to compare procedures.

In Abaqus/CAE:  File > Run Script... > models/cantilever.py
    Builds the models and jobs in the open session and sets the work
    directory to jobs/. Submit from the Job Manager; every finished job is
    exported to results/ automatically.

From a terminal in the repository root:
    abaqus cae noGUI=models/cantilever.py -- --write   # build + write .inp
    abaqus cae noGUI=models/cantilever.py -- --run     # build + run all jobs

Model      100 x 10 mm plane-stress steel beam, thickness 10 mm, CPS4R 80 x 8,
           clamped at x = 0, 100 N shear load on the free end
           static: load ramped | dynamic: load applied suddenly -> vibration
History    TIP   node, top corner of the free end     U2 (+ V2, A2 if dynamic)
           GAUGE element at x = 10 mm, top fibre      S11, LE11, MISES
           MODEL whole model                          ALLSE, ALLKE, ALLWK, ETOTAL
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

L, H, T = 100.0, 10.0, 10.0      # length, height, thickness [mm]
SEED = 1.25                      # element size [mm] -> 80 x 8 elements
LOAD = 100.0                     # total tip load [N]
GAUGE_X = 10.0                   # x of the stress gauge element [mm]
DURATION = 5e-3                  # dynamic step time [s], ~4 periods at E = 210 GPa
POINTS = 500                     # history points per curve in dynamic steps
NU, RHO = 0.3, 7.85e-9           # steel

CASES = [  # job/model name, procedure, Young's modulus [MPa]
    ('Cantilever-Static',      'static',   210000.0),
    ('Cantilever-ImplicitDyn', 'implicit', 210000.0),
    ('Cantilever-Explicit',    'explicit', 210000.0),
]


def build(name, procedure='explicit', E=210000.0):
    """Create (or replace) one cantilever model and its job.

    procedure: 'static', 'implicit' (implicit dynamic) or 'explicit'.
    Returns the job.
    """
    if name in mdb.models:
        del mdb.models[name]
    m = mdb.Model(name=name, description='Cantilever, %s, E=%g' % (procedure, E))

    # Part, material, section
    sk = m.ConstrainedSketch(name='profile', sheetSize=2 * L)
    sk.rectangle(point1=(0.0, 0.0), point2=(L, H))
    p = m.Part(name='BEAM', dimensionality=TWO_D_PLANAR, type=DEFORMABLE_BODY)
    p.BaseShell(sketch=sk)
    mat = m.Material(name='STEEL')
    mat.Elastic(table=((E, NU),))
    mat.Density(table=((RHO,),))
    m.HomogeneousSolidSection(name='SECTION', material='STEEL', thickness=T)
    p.SectionAssignment(region=p.Set(name='ALL', faces=p.faces[:]), sectionName='SECTION')

    # Named sets: these names become the curve names after export
    p.Set(name='FIX', edges=p.edges.findAt(((0.0, H / 2, 0.0),)))
    p.Set(name='TIP', vertices=p.vertices.findAt(((L, H, 0.0),)))
    p.Surface(name='END', side1Edges=p.edges.findAt(((L, H / 2, 0.0),)))

    # Mesh, then the gauge element (a mesh set, so it is made after meshing)
    library = EXPLICIT if procedure == 'explicit' else STANDARD
    p.setMeshControls(regions=p.faces[:], elemShape=QUAD, technique=STRUCTURED)
    p.setElementType(regions=(p.faces[:],), elemTypes=(
        mesh.ElemType(elemCode=CPS4R, elemLibrary=library, hourglassControl=ENHANCED),))
    p.seedPart(size=SEED, deviationFactor=0.1, minSizeFactor=0.1)
    p.generateMesh()
    tol = 1e-3 * SEED
    p.Set(name='GAUGE', elements=p.elements.getByBoundingBox(
        xMin=GAUGE_X - tol, xMax=GAUGE_X + SEED + tol,
        yMin=H - SEED - tol, yMax=H + tol, zMin=-tol, zMax=tol))

    a = m.rootAssembly
    a.DatumCsysByDefault(CARTESIAN)
    inst = a.Instance(name='BEAM-1', part=p, dependent=ON)

    # Step and load history
    if procedure == 'static':
        m.StaticStep(name='Load', previous='Initial', nlgeom=ON, initialInc=0.05, maxInc=0.05)
        m.TabularAmplitude(name='LOAD', data=((0.0, 0.0), (1.0, 1.0)))       # ramp
    elif procedure == 'implicit':
        m.ImplicitDynamicsStep(name='Load', previous='Initial', nlgeom=ON,
                               timePeriod=DURATION, timeIncrementationMethod=FIXED,
                               initialInc=DURATION / POINTS, maxNumInc=10 * POINTS)
        m.TabularAmplitude(name='LOAD', data=((0.0, 1.0), (DURATION, 1.0)))  # sudden
    elif procedure == 'explicit':
        m.ExplicitDynamicsStep(name='Load', previous='Initial', nlgeom=ON, timePeriod=DURATION)
        m.TabularAmplitude(name='LOAD', data=((0.0, 1.0), (DURATION, 1.0)))  # sudden
    else:
        raise ValueError('procedure must be static, implicit or explicit, not %r' % procedure)

    m.EncastreBC(name='FIX', createStepName='Initial', region=inst.sets['FIX'])
    m.SurfaceTraction(name='TIP_LOAD', createStepName='Load', region=inst.surfaces['END'],
                      magnitude=LOAD / (H * T), directionVector=((0.0, 0.0, 0.0), (0.0, -1.0, 0.0)),
                      distributionType=UNIFORM, traction=GENERAL, follower=OFF, amplitude='LOAD')

    # History output: one request per named set
    cae.request_history(m, 'Load', {
        'TIP': ('U2',) if procedure == 'static' else ('U2', 'V2', 'A2'),
        'GAUGE': ('S11', 'LE11', 'MISES'),
        'MODEL': ('ALLSE', 'ALLKE', 'ALLWK', 'ETOTAL'),
    }, points=POINTS)

    if name in mdb.jobs:
        del mdb.jobs[name]
    return mdb.Job(name=name, model=name, description=m.description)


def main(argv, cases=CASES, cae_file='cantilever.cae'):
    cae.use_job_folder()
    jobs = [build(*case) for case in cases]
    if 'Model-1' in mdb.models and len(mdb.models['Model-1'].parts) == 0:
        del mdb.models['Model-1']  # CAE's empty default model
    if '--run' in argv:
        cae.run(jobs)
    elif '--write' in argv:
        cae.write_inputs(jobs)
    if '--run' in argv or '--write' in argv:
        mdb.saveAs(pathName=os.path.join(cae.JOBS, cae_file))
    print('[abqhist] built %d models in %s' % (len(jobs), cae.JOBS))


if __name__ == '__main__':
    main(sys.argv)
