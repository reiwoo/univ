import numpy as np

def cg(A, f, tol=1.0e-9, maxiter=10000):
    """Solve the linear system Ax = b by conjugate gradient method
    """
    n = len(f)
    x = np.zeros(n)
    r = A @ x - f
    s = r.copy()
    for k in range(1, maxiter + 1):
        As = A @ s
        alpha = (r @ r) / (s @ As)
        x = x - alpha * s
        r = A @ x - f
        if np.linalg.norm(r) < tol:
            break
        beta = -(r @ As) / (s @ As)
        s = r + beta * s
    return x, k

def hilbert(n):
    i = np.arange(n)
    return 1.0 / (i[:, None] + i[None, :] + 1)

if __name__ == "__main__":
    print(f"{'n':>5} {'итераций':>9} {'невязка':>10} {'max|x-1|':>10}")
    for n in (4, 5, 10, 25, 50, 100, 200, 500, 1000):
        A = hilbert(n)
        f = A.sum(axis=1)
        x, it = cg(A, f)
        print(f"{n:>5} {it:>9} {np.linalg.norm(A @ x - f):>10.1e} {np.max(np.abs(x - 1)):>10.1e}")