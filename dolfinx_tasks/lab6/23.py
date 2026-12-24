import numpy as np
from mpi4py import MPI
from dolfinx import mesh, fem
import ufl

np.set_printoptions(linewidth=200, precision=4, suppress=True)
N = 5
x_nodes = np.linspace(0.0, 1.0, N + 1)
domain = mesh.create_unit_interval(MPI.COMM_WORLD, N)
V = fem.functionspace(domain, ("Lagrange", 1))
u = ufl.TrialFunction(V)
v = ufl.TestFunction(V)

order = np.argsort(V.tabulate_dof_coordinates()[:, 0])

k = 80.0
A1 = np.zeros((N + 1, N + 1))
for ci in range(N):
    i, j = ci, ci + 1
    h = x_nodes[j] - x_nodes[i]
    A1[i, i] += k / h
    A1[i, j] += -k / h
    A1[j, i] += -k / h
    A1[j, j] += k / h
kk = fem.Constant(domain, k)
a1 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx)
A1_fem = fem.assemble_matrix(a1).to_dense()[np.ix_(order, order)]
print(A1)
print(A1_fem)



k = 7.0
r = 0.1
A2 = np.zeros((N + 1, N + 1))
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

kk = fem.Constant(domain, k)
rr = fem.Constant(domain, r)
a2 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx + rr * u * v * ufl.dx)
A2_fem = fem.assemble_matrix(a2).to_dense()[np.ix_(order, order)]
print(A2)
print(A2_fem)