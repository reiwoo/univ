import csv
import time
import numpy
import ufl
from dolfinx.fem import Function, dirichletbc, functionspace, locate_dofs_topological
from dolfinx.fem.petsc import LinearProblem
from dolfinx.mesh import create_unit_square, locate_entities_boundary
from mpi4py import MPI
from ufl import SpatialCoordinate, TestFunction, TrialFunction, dx, grad, inner

MESH_SIZES = [16, 32, 64, 128, 256]
RTOL, ATOL, MAX_IT = 1e-8, 1e-12, 20000
task = "https://jsdokken.com/dolfinx-tutorial/stable/chapter4/solvers.html"

CONFIGS = [
    ("cg", "none"),
    ("cg", "jacobi"),
    ("cg", "sor"),
    ("cg", "icc"),
    ("cg", "gamg"),
    ("cg", "hypre"),
    ("gmres", "none"),
    ("gmres", "jacobi"),
    ("gmres", "ilu"),
    ("gmres", "gamg"),
    ("bcgs", "ilu"),
    ("minres", "none"),
]


def u_ex(mod):
    return lambda x: mod.cos(2 * mod.pi * x[0]) * mod.cos(2 * mod.pi * x[1])

def run_case(N, ksp_type, pc_type, tag):
    
    mesh = create_unit_square(MPI.COMM_WORLD, N, N)
    x = SpatialCoordinate(mesh)
    f = -ufl.div(ufl.grad(u_ex(ufl)(x)))

    V = functionspace(mesh, ("Lagrange", 1))
    u, v = TrialFunction(V), TestFunction(V)
    a = inner(grad(u), grad(v)) * dx
    L = f * v * dx

    u_bc = Function(V)
    u_bc.interpolate(u_ex(numpy))
    fdim = mesh.topology.dim - 1
    facets = locate_entities_boundary(mesh, fdim, lambda x: numpy.full(x.shape[1], True))
    dofs = locate_dofs_topological(V, fdim, facets)
    bcs = [dirichletbc(u_bc, dofs)]

    if ksp_type == "preonly":
        opts = {"ksp_type": "preonly", "pc_type": "lu"}
    else:
        opts = {"ksp_type": ksp_type, "pc_type": pc_type, "ksp_rtol": RTOL,
                "ksp_atol": ATOL, "ksp_max_it": MAX_IT}

    problem = LinearProblem(a, L, bcs=bcs, petsc_options=opts,
                            petsc_options_prefix=f"p8_{tag}_")
    t0 = time.perf_counter()
    uh = problem.solve()
    dt = time.perf_counter() - t0
    ksp = problem.solver
    its = 1 if ksp_type == "preonly" else ksp.getIterationNumber()
    reason = ksp.getConvergedReason()

    # ошибка в узлах относительно точного решения (для проверки корректности)
    u_ref = Function(V)
    u_ref.interpolate(u_ex(numpy))
    err = float(numpy.max(numpy.abs(uh.x.array - u_ref.x.array)))
    return V.dofmap.index_map.size_global, its, reason, dt, err


def main():
    rows = []
    configs = [("preonly", "lu")] + CONFIGS  # прямой метод - для сравнения
    print(f"{'N':>5} {'dofs':>8} {'ksp':>8} {'pc':>7} {'iters':>6} {'reason':>7} {'time,s':>8} {'max_err':>10}")
    for N in MESH_SIZES:
        for k, (ksp_type, pc_type) in enumerate(configs):
            try:
                ndofs, its, reason, dt, err = run_case(N, ksp_type, pc_type, f"{N}_{k}")
                row = [N, ndofs, ksp_type, pc_type, its, reason, f"{dt:.4f}", f"{err:.3e}"]
            except Exception as e:  # например, нет hypre / icc в параллели
                row = [N, "", ksp_type, pc_type, "", "error", "", str(e).splitlines()[0][:40]]
            rows.append(row)
            print(f"{row[0]:>5} {row[1]:>8} {row[2]:>8} {row[3]:>7} {row[4]:>6} {row[5]:>7} {row[6]:>8} {row[7]:>10}")

    with open("iterations.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["N", "dofs", "ksp_type", "pc_type", "iterations",
                    "converged_reason", "time_s", "max_nodal_error"])
        w.writerows(rows)
    print("\nСохранено в iterations.csv (reason > 0 - сошлось, < 0 - расходимость/лимит итераций)")


if __name__ == "__main__":
    main()