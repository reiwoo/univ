from pathlib import Path
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from mpi4py import MPI
import ufl
from dolfinx import fem, geometry, default_scalar_type
from dolfinx.io import gmsh, VTKFile
from dolfinx.fem.petsc import LinearProblem

# --- 1. Сетка и теги из mesh.geo ---
mesh_data = gmsh.read_from_msh("mesh.msh", MPI.COMM_WORLD, gdim=2)
domain = mesh_data.mesh
cell_tags = mesh_data.cell_tags
facet_tags = mesh_data.facet_tags

tdim = domain.topology.dim
fdim = tdim - 1
domain.topology.create_connectivity(tdim, fdim)
domain.topology.create_connectivity(fdim, tdim)
domain.topology.create_connectivity(tdim, 0)
domain.topology.create_connectivity(fdim, 0)

a_bot, g_bot = 5.0, 0.5
a_top, g_top = 10.0, 0.2
u_left, u_right = 0.0, 1.0

out_dir = Path("result")
out_dir.mkdir(exist_ok=True)

# --- 2. FEM (Lagrange P1) ---
V = fem.functionspace(domain, ("Lagrange", 1))
u = ufl.TrialFunction(V)
v = ufl.TestFunction(V)

Q = fem.functionspace(domain, ("DG", 0))
k_fem = fem.Function(Q, name="k")
k_fem.x.array[cell_tags.find(10)] = 1.0     # Omega_out
k_fem.x.array[cell_tags.find(11)] = 10.0    # Omega_in

ds = ufl.Measure("ds", domain=domain, subdomain_data=facet_tags)

a_form = (
    k_fem * ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx
    + a_bot * u * v * ds(3)
    + a_top * u * v * ds(4)
)
L_form = a_bot * g_bot * v * ds(3) + a_top * g_top * v * ds(4)

dofs_L = fem.locate_dofs_topological(V, fdim, facet_tags.find(1))
dofs_R = fem.locate_dofs_topological(V, fdim, facet_tags.find(2))
bcs = [
    fem.dirichletbc(default_scalar_type(u_left), dofs_L, V),
    fem.dirichletbc(default_scalar_type(u_right), dofs_R, V),
]

uh_fem = fem.Function(V, name="u_fem")
problem = LinearProblem(
    a_form,
    L_form,
    bcs=bcs,
    u=uh_fem,
    petsc_options_prefix="fem_",
    petsc_options={"ksp_type": "preonly", "pc_type": "lu"},
)
uh_fem = problem.solve()
uh_fem.name = "u_fem"

with VTKFile(domain.comm, str(out_dir / "solution_fem.pvd"), "w") as vtk:
    vtk.write_function(uh_fem)
    vtk.write_function(k_fem)

pt = np.array([[0.5, 0.5, 0.0]])
tree = geometry.bb_tree(domain, tdim)
cand = geometry.compute_collisions_points(tree, pt)
cell_0 = geometry.compute_colliding_cells(domain, cand, pt).array[0]
u_fem_center = float(uh_fem.eval(pt, [cell_0])[0])

# --- 3. FVM (TPFA, DG 0 на том же mesh.msh) ---
num_cells = domain.topology.index_map(tdim).size_local
num_facets = domain.topology.index_map(fdim).size_local

x_coords = domain.geometry.x
c_to_v = domain.topology.connectivity(tdim, 0)
f_to_v = domain.topology.connectivity(fdim, 0)
f_to_c = domain.topology.connectivity(fdim, tdim)

cell_centers = np.array([x_coords[c_to_v.links(c)].mean(axis=0)[:2] for c in range(num_cells)])
facet_centers = np.array([x_coords[f_to_v.links(f)].mean(axis=0)[:2] for f in range(num_facets)])

k_cell = np.ones(num_cells, dtype=float)
k_cell[cell_tags.find(10)] = 1.0
k_cell[cell_tags.find(11)] = 10.0

facet_tag_arr = np.zeros(num_facets, dtype=int)
for tag in (1, 2, 3, 4):
    idx_f = facet_tags.find(tag)
    facet_tag_arr[idx_f[idx_f < num_facets]] = tag

A_fvm = sp.lil_matrix((num_cells, num_cells), dtype=float)
rhs_fvm = np.zeros(num_cells, dtype=float)

def harm(a, b):
    return 2.0 * a * b / (a + b)

for f in range(num_facets):
    cells = f_to_c.links(f)
    verts = x_coords[f_to_v.links(f)]
    length = np.linalg.norm(verts[1] - verts[0])

    if len(cells) == 2:
        c1, c2 = int(cells[0]), int(cells[1])
        if c1 >= num_cells or c2 >= num_cells:
            continue
        d = np.linalg.norm(cell_centers[c2] - cell_centers[c1])
        if d == 0.0:
            continue
        T = harm(k_cell[c1], k_cell[c2]) * length / d
        A_fvm[c1, c1] += T
        A_fvm[c2, c2] += T
        A_fvm[c1, c2] -= T
        A_fvm[c2, c1] -= T
    else:
        c = int(cells[0])
        if c >= num_cells:
            continue
        d = np.linalg.norm(facet_centers[f] - cell_centers[c])
        if d == 0.0:
            continue
        tag = facet_tag_arr[f]
        if tag == 1:          # Gamma_L: Дирихле 0.0
            T = k_cell[c] * length / d
            A_fvm[c, c] += T
            rhs_fvm[c] += T * u_left
        elif tag == 2:        # Gamma_R: Дирихле 1.0
            T = k_cell[c] * length / d
            A_fvm[c, c] += T
            rhs_fvm[c] += T * u_right
        elif tag == 3:        # Gamma_B: Робин
            T = length / (d / k_cell[c] + 1.0 / a_bot)
            A_fvm[c, c] += T
            rhs_fvm[c] += T * g_bot
        elif tag == 4:        # Gamma_T: Робин
            T = length / (d / k_cell[c] + 1.0 / a_top)
            A_fvm[c, c] += T
            rhs_fvm[c] += T * g_top

u_fvm_vec = spla.spsolve(A_fvm.tocsr(), rhs_fvm)
uh_fvm = fem.Function(Q, name="u_fvm")
uh_fvm.x.array[:num_cells] = u_fvm_vec

with VTKFile(domain.comm, str(out_dir / "solution_fvm.pvd"), "w") as vtk:
    vtk.write_function(uh_fvm)

nearest_cell = int(np.argmin(np.linalg.norm(cell_centers - np.array([0.5, 0.5]), axis=1)))
u_fvm_center = float(u_fvm_vec[nearest_cell])

# --- 4. FDM (регулярная сетка N x N, R = 0.2) ---
N = 100
h = 1.0 / N
coords_1d = (np.arange(N) + 0.5) * h
X, Y = np.meshgrid(coords_1d, coords_1d, indexing="ij")
k_fdm = np.where((X - 0.5) ** 2 + (Y - 0.5) ** 2 <= 0.2 ** 2, 10.0, 1.0)

n_dof = N * N
A_fdm = sp.lil_matrix((n_dof, n_dof), dtype=float)
b_fdm = np.zeros(n_dof, dtype=float)

def idx(i, j):
    return i * N + j

for i in range(N):
    for j in range(N):
        p = idx(i, j)
        diag = 0.0

        if i == 0:
            T_L = 2.0 * k_fdm[i, j] / h
            diag += T_L
            b_fdm[p] += T_L * u_left
        else:
            T_L = harm(k_fdm[i - 1, j], k_fdm[i, j])
            diag += T_L
            A_fdm[p, idx(i - 1, j)] -= T_L

        if i == N - 1:
            T_R = 2.0 * k_fdm[i, j] / h
            diag += T_R
            b_fdm[p] += T_R * u_right
        else:
            T_R = harm(k_fdm[i, j], k_fdm[i + 1, j])
            diag += T_R
            A_fdm[p, idx(i + 1, j)] -= T_R

        if j == 0:
            T_B = 1.0 / (1.0 / a_bot + 0.5 * h / k_fdm[i, j])
            diag += T_B
            b_fdm[p] += T_B * g_bot
        else:
            T_B = harm(k_fdm[i, j - 1], k_fdm[i, j])
            diag += T_B
            A_fdm[p, idx(i, j - 1)] -= T_B

        if j == N - 1:
            T_T = 1.0 / (1.0 / a_top + 0.5 * h / k_fdm[i, j])
            diag += T_T
            b_fdm[p] += T_T * g_top
        else:
            T_T = harm(k_fdm[i, j], k_fdm[i, j + 
