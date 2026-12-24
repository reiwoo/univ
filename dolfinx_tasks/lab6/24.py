import numpy as np
from mpi4py import MPI
from dolfinx import mesh, fem, default_scalar_type
import ufl

np.set_printoptions(linewidth=200, precision=4, suppress=True)

N = 5
x_nodes = np.linspace(0.0, 1.0, N + 1)
domain = mesh.create_unit_interval(MPI.COMM_WORLD, N)
V = fem.functionspace(domain, ("Lagrange", 1))
u = ufl.TrialFunction(V)
v = ufl.TestFunction(V)
order = np.argsort(V.tabulate_dof_coordinates()[:, 0])
left = fem.locate_dofs_geometrical(V, lambda x: np.isclose(x[0], 0.0))
right = fem.locate_dofs_geometrical(V, lambda x: np.isclose(x[0], 1.0))

k = 80.0
f = 6.0

A1 = np.zeros((N + 1, N + 1))
b1 = np.zeros(N + 1)
for ci in range(N):
    i, j = ci, ci + 1
    h = x_nodes[j] - x_nodes[i]
    A1[i, i] += k / h
    A1[i, j] += -k / h
    A1[j, i] += -k / h
    A1[j, j] += k / h
    b1[i] += f * h / 2
    b1[j] += f * h / 2

A1[0, :] = 0.0
A1[0, 0] = 1.0
A1[N, :] = 0.0
A1[N, N] = 1.0
b1[0] = 1.0
b1[N] = 0.0
print(A1)
u1 = np.linalg.solve(A1, b1)

kk = fem.Constant(domain, default_scalar_type(k))
ff = fem.Constant(domain, default_scalar_type(f))
a1 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx)
L1 = fem.form(ff * v * ufl.dx)
bc_left = fem.dirichletbc(default_scalar_type(1.0), left, V)
bc_right = fem.dirichletbc(default_scalar_type(0.0), right, V)
bcs = [bc_left, bc_right]
A1_fem = fem.assemble_matrix(a1, bcs=bcs).to_dense()
b1_fem = fem.assemble_vector(L1)
fem.apply_lifting(b1_fem.array, [a1], bcs=[bcs])
fem.set_bc(b1_fem.array, bcs)

u1_fem = np.linalg.solve(A1_fem, b1_fem.array)[order]

print("Ручное решение:  ", u1)
print("Решение dolfinx: ", u1_fem)
print()


k = 7.0
r = 0.1
f = 3.0
A2 = np.zeros((N + 1, N + 1))
b2 = np.zeros(N + 1)
for ci in range(N):
    i, j = ci, ci + 1
    h = x_nodes[j] - x_nodes[i]
    A2[i, i] += k / h
    A2[i, j] += -k / h
    A2[j, i] += -k / h
    A2[j, j] += k / h
    A2[i, i] += r * h / 3
    A2[i, j] += r * h / 6
    A2[j, i] += r * h / 6
    A2[j, j] += r * h / 3
    b2[i] += f * h / 2
    b2[j] += f * h / 2


A2[0, :] = 0.0
A2[0, 0] = 1.0
b2[0] = 5.0
print(A2)
u2 = np.linalg.solve(A2, b2)

kk = fem.Constant(domain, default_scalar_type(k))
rr = fem.Constant(domain, default_scalar_type(r))
ff = fem.Constant(domain, default_scalar_type(f))
a2 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx + rr * u * v * ufl.dx)
L2 = fem.form(ff * v * ufl.dx)
bc_left = fem.dirichletbc(default_scalar_type(5.0), left, V)
bcs = [bc_left]

A2_fem = fem.assemble_matrix(a2, bcs=bcs).to_dense()
b2_fem = fem.assemble_vector(L2)
fem.apply_lifting(b2_fem.array, [a2], bcs=[bcs])
fem.set_bc(b2_fem.array, bcs)
u2_fem = np.linalg.solve(A2_fem, b2_fem.array)[order]

print("Ручное решение:  ", u2)
print("Решение dolfinx: ", u2_fem)