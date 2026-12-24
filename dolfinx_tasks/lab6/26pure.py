import numpy as np
from mpi4py import MPI
from dolfinx import mesh, fem, default_scalar_type
import ufl
import matplotlib.pyplot as plt

np.set_printoptions(linewidth=250, precision=2, suppress=True)

n = 8
domain = mesh.create_unit_square(MPI.COMM_WORLD, n, n)
V = fem.functionspace(domain, ("Lagrange", 1))
u = ufl.TrialFunction(V)
v = ufl.TestFunction(V)
xy = V.tabulate_dof_coordinates()

k = 1.0
r = 0.1
f = 1.0

kk = fem.Constant(domain, default_scalar_type(k))
rr = fem.Constant(domain, default_scalar_type(r))
ff = fem.Constant(domain, default_scalar_type(f))

a1 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx
              + rr * u * v * ufl.dx)
L1 = fem.form(ff * v * ufl.dx)
domain.topology.create_connectivity(1, 2)
facets = mesh.exterior_facet_indices(domain.topology)
dofs_all = fem.locate_dofs_topological(V, 1, facets)
bc1 = fem.dirichletbc(default_scalar_type(0.0), dofs_all, V)

A1 = fem.assemble_matrix(a1, bcs=[bc1]).to_dense()
b1 = fem.assemble_vector(L1)
fem.apply_lifting(b1.array, [a1], bcs=[[bc1]])
fem.set_bc(b1.array, [bc1])
u1 = np.linalg.solve(A1, b1.array)

print("Пункт 1. Матрица (с учётом граничных условий), размер", A1.shape)
print(A1)
print("max u =", u1.max())
print()


k = 0.3
f = 1.0

kk = fem.Constant(domain, default_scalar_type(k))
ff = fem.Constant(domain, default_scalar_type(f))

a2 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx)
L2 = fem.form(ff * v * ufl.dx)
def on_gamma1(x):
    return np.isclose(x[0], 0.0)

dofs_g1 = fem.locate_dofs_geometrical(V, on_gamma1)
bc2 = fem.dirichletbc(default_scalar_type(0.0), dofs_g1, V)
A2 = fem.assemble_matrix(a2, bcs=[bc2]).to_dense()
b2 = fem.assemble_vector(L2)
fem.apply_lifting(b2.array, [a2], bcs=[[bc2]])
fem.set_bc(b2.array, [bc2])

u2 = np.linalg.solve(A2, b2.array)

print("Пункт 2. Матрица (с учётом граничных условий), размер", A2.shape)
print(A2)
print("max u =", u2.max())


fig, ax = plt.subplots(2, 2, figsize=(10, 9))
ax[0, 0].spy(A1)
ax[0, 0].set_title("Пункт 1: структура матрицы")
ax[0, 1].tricontourf(xy[:, 0], xy[:, 1], u1, levels=20)
ax[0, 1].set_title("Пункт 1: решение u")
ax[1, 0].spy(A2)
ax[1, 0].set_title("Пункт 2: структура матрицы")
ax[1, 1].tricontourf(xy[:, 0], xy[:, 1], u2, levels=20)
ax[1, 1].set_title("Пункт 2: решение u")
plt.tight_layout()
plt.show()