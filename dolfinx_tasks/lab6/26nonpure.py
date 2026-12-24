import numpy as np
from mpi4py import MPI
from dolfinx import mesh, fem, default_scalar_type
import ufl

np.set_printoptions(linewidth=300, precision=2, suppress=True)

n = 4
domain = mesh.create_unit_square(MPI.COMM_WORLD, n, n)
V = fem.functionspace(domain, ("Lagrange", 1))
u = ufl.TrialFunction(V)
v = ufl.TestFunction(V)

xy = V.tabulate_dof_coordinates()[:, :2]
cells = V.dofmap.list
nd = xy.shape[0]
order = np.lexsort((xy[:, 0], xy[:, 1]))


K = np.zeros((nd, nd))
M = np.zeros((nd, nd))
F = np.zeros(nd)

for c in range(cells.shape[0]):
    dofs = cells[c]
    p = xy[dofs]

    C = np.array([[1.0, p[0, 0], p[0, 1]],
                  [1.0, p[1, 0], p[1, 1]],
                  [1.0, p[2, 0], p[2, 1]]])
    S = 0.5 * abs(np.linalg.det(C))
    G = np.linalg.inv(C)[1:, :] 

    Ke = S * G.T @ G
    Me = S / 12 * np.array([[2, 1, 1], [1, 2, 1], [1, 1, 2]])
    Fe = S / 3 * np.ones(3)

    for a in range(3):
        F[dofs[a]] += Fe[a]
        for b in range(3):
            K[dofs[a], dofs[b]] += Ke[a, b]
            M[dofs[a], dofs[b]] += Me[a, b]

print("Матрица жёсткости K до граничных условий (размер", K.shape, "):")
print(K[np.ix_(order, order)])
print()


k, r, f = 1.0, 0.1, 1.0
A1 = k * K + r * M
b1 = f * F

bnd = np.where(np.isclose(xy[:, 0], 0) | np.isclose(xy[:, 0], 1) |
               np.isclose(xy[:, 1], 0) | np.isclose(xy[:, 1], 1))[0]
for i in bnd:
    g = 0.0
    b1 -= A1[:, i] * g
    A1[i, :] = 0.0
    A1[:, i] = 0.0
    A1[i, i] = 1.0
    b1[i] = g

u1 = np.linalg.solve(A1, b1)

kk = fem.Constant(domain, default_scalar_type(k))
rr = fem.Constant(domain, default_scalar_type(r))
ff = fem.Constant(domain, default_scalar_type(f))
a1 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx
              + rr * u * v * ufl.dx)
L1 = fem.form(ff * v * ufl.dx)

tdim = domain.topology.dim
domain.topology.create_connectivity(tdim - 1, tdim)
facets = mesh.exterior_facet_indices(domain.topology)
dofs_all = fem.locate_dofs_topological(V, tdim - 1, facets)
facets = mesh.exterior_facet_indices(domain.topology)
dofs_all = fem.locate_dofs_topological(V, 1, facets)
bc1 = fem.dirichletbc(default_scalar_type(0.0), dofs_all, V)

A1_fem = fem.assemble_matrix(a1, bcs=[bc1]).to_dense()
b1_fem = fem.assemble_vector(L1)
fem.apply_lifting(b1_fem.array, [a1], bcs=[[bc1]])
fem.set_bc(b1_fem.array, [bc1])
u1_fem = np.linalg.solve(A1_fem, b1_fem.array)

print("Пункт 1. Ручная матрица:")
print(A1[np.ix_(order, order)])
print("Пункт 1. Матрица dolfinx:")
print(A1_fem[np.ix_(order, order)])
print("Матрицы совпадают:", np.allclose(A1, A1_fem))
print("Правые части совпадают:", np.allclose(b1, b1_fem.array))
print("Решения совпадают:", np.allclose(u1, u1_fem))
print()


k, r, f = 0.3, 0.0, 1.0
A2 = k * K + r * M
b2 = f * F

gamma1 = np.where(np.isclose(xy[:, 0], 0.0))[0]
for i in gamma1:
    g = 0.0
    b2 -= A2[:, i] * g
    A2[i, :] = 0.0
    A2[:, i] = 0.0
    A2[i, i] = 1.0
    b2[i] = g
u2 = np.linalg.solve(A2, b2)

kk = fem.Constant(domain, default_scalar_type(k))
a2 = fem.form(kk * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx)
L2 = fem.form(ff * v * ufl.dx)

dofs_g1 = fem.locate_dofs_geometrical(V, lambda x: np.isclose(x[0], 0.0))
bc2 = fem.dirichletbc(default_scalar_type(0.0), dofs_g1, V)

A2_fem = fem.assemble_matrix(a2, bcs=[bc2]).to_dense()
b2_fem = fem.assemble_vector(L2)
fem.apply_lifting(b2_fem.array, [a2], bcs=[[bc2]])
fem.set_bc(b2_fem.array, [bc2])
u2_fem = np.linalg.solve(A2_fem, b2_fem.array)

print("Пункт 2. Ручная матрица:")
print(A2[np.ix_(order, order)])
print("Пункт 2. Матрица dolfinx:")
print(A2_fem[np.ix_(order, order)])
print("Матрицы совпадают:", np.allclose(A2, A2_fem))
print("Правые части совпадают:", np.allclose(b2, b2_fem.array))
print("Решения совпадают:", np.allclose(u2, u2_fem))