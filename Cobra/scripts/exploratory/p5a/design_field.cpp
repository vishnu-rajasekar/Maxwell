// P5a field stage: a smooth 4-PolyVector field (Diamanti et al. 2014, via Directional), softly aligned to
// per-face constraint vectors. The library's own checks are gone under NDEBUG and its CartesianField root
// conversion always returns true, so this driver checks the solve's residual itself and calls the matrix
// version of the root conversion. Spec: INCREMENT_12_P5A_FIELD_TO_MESH.md, step 2.
// Usage: design_field mesh.off constraints.txt wSmooth wRoSy outdir
// constraints.txt: lines "face x y z weight". Exit: 0 ok, 10 FIELD_ERROR (reason on stdout).
#include <cmath>
#include <complex>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>
#include <Eigen/Core>
#include <directional/TriMesh.h>
#include <directional/PCFaceTangentBundle.h>
#include <directional/CartesianField.h>
#include <directional/readOFF.h>
#include <directional/polyvector_field.h>
#include <directional/polyvector_to_raw.h>

static int fail(const std::string& why) { std::cout << "FIELD_ERROR " << why << std::endl; return 10; }

static std::ofstream out(const std::string& path) { std::ofstream f(path); f << std::setprecision(17); return f; }

int main(int argc, char** argv) {
  if (argc < 6) { std::cerr << "usage: design_field mesh.off constraints.txt wSmooth wRoSy outdir\n"; return 2; }
  const std::string dir = argv[5];
  directional::TriMesh mesh; directional::PCFaceTangentBundle ftb;
  directional::readOFF(argv[1], mesh); ftb.init(mesh);
  std::ifstream f(argv[2]); std::vector<int> fs; std::vector<Eigen::Vector3d> vs; std::vector<double> ws;
  int fi; double x, y, z, w;
  while (f >> fi >> x >> y >> z >> w) { fs.push_back(fi); vs.push_back(Eigen::Vector3d(x, y, z)); ws.push_back(w); }
  directional::PolyVectorData pv; pv.N = 4; pv.tb = &ftb; pv.verbose = false;
  pv.constSpaces.resize(fs.size()); pv.constVectors.resize(fs.size(), 3); pv.wAlignment.resize(fs.size());
  for (size_t i = 0; i < fs.size(); i++) { pv.constSpaces(i) = fs[i]; pv.constVectors.row(i) = vs[i]; pv.wAlignment(i) = ws[i]; }
  pv.wSmooth = std::atof(argv[3]); pv.wRoSy = std::atof(argv[4]);
  directional::CartesianField pvField;
  directional::polyvector_field(pv, pvField);

  {  auto r = out(dir + "/reduced_dofs.txt"); for (Eigen::Index i = 0; i < pv.reducedDofs.size(); i++) r << pv.reducedDofs(i).real() << " " << pv.reducedDofs(i).imag() << "\n"; }
  {  auto c = out(dir + "/coefficients.txt"); c << pvField.intField << "\n"; }
  if (!pv.reducedDofs.allFinite()) return fail("the field solve gave non-finite unknowns");
  const double rhs = pv.totalRhs.norm();
  const double residual = (pv.totalLhs * pv.reducedDofs - pv.totalRhs).norm() / rhs;
  {  auto r = out(dir + "/field_check.txt"); r << "residual " << residual << "\n"; }
  if (!std::isfinite(residual) || residual > 1e-8) return fail("the field solve's residual is " + std::to_string(residual));

  Eigen::MatrixXcd roots;
  const bool converged = directional::polyvector_to_raw(pvField.intField, 4, roots, true, false, 1e-8);
  {  auto r = out(dir + "/field_check.txt"); r << "residual " << residual << "\nroots_converged " << converged << "\n"; }
  if (!converged) return fail("the root conversion did not converge");
  {  auto r = out(dir + "/roots.txt");
     for (Eigen::Index i = 0; i < roots.rows(); i++) { for (Eigen::Index j = 0; j < roots.cols(); j++) r << roots(i, j).real() << " " << roots(i, j).imag() << " "; r << "\n"; } }
  double smallest = std::numeric_limits<double>::infinity();
  for (Eigen::Index i = 0; i < roots.rows(); i++) for (Eigen::Index j = 0; j < roots.cols(); j++) {
    if (!std::isfinite(roots(i, j).real()) || !std::isfinite(roots(i, j).imag())) return fail("a non-finite root");
    smallest = std::min(smallest, std::abs(roots(i, j)));
  }
  if (smallest <= 0.0) return fail("a zero root");
  Eigen::MatrixXcd unit = roots.array() / roots.array().abs().cast<std::complex<double>>();
  for (Eigen::Index i = 0; i < unit.rows(); i++) {   // anticlockwise in the face's own frame: u, v, -u, -v
    const std::complex<double> a = unit(i, 0), b = unit(i, 1);
    if (a.real() * b.imag() - a.imag() * b.real() <= 0.0) return fail("vectors not anticlockwise on face " + std::to_string(i));
    if (std::abs(unit(i, 2) + a) > 1e-9 || std::abs(unit(i, 3) + b) > 1e-9) return fail("vectors not sign-symmetric on face " + std::to_string(i));
  }
  // integrate targets each vector as a function's gradient, so panel lines run perpendicular to it. The unit dual
  // pair puts the panel lines along the designed directions; a perpendicular pair comes back unchanged.
  const std::complex<double> quarter(0.0, 1.0);
  Eigen::MatrixXcd dual(unit.rows(), 4);
  dual.col(0) = -quarter * unit.col(1);
  dual.col(1) = quarter * unit.col(0);
  dual.col(2) = -dual.col(0);
  dual.col(3) = -dual.col(1);
  directional::CartesianField raw;
  raw.init(ftb, directional::fieldTypeEnum::RAW_FIELD, 4);
  raw.set_intrinsic_field(dual);
  {  auto r = out(dir + "/raw.rawfield"); r << 4 << " " << raw.extField.rows() << "\n" << raw.extField << "\n"; }
  {  auto r = out(dir + "/field_check.txt"); r << "residual " << residual << "\nroots_converged " << converged << "\nsmallest_root " << smallest << "\n"; }
  std::cout << "FIELD_OK residual " << residual << " smallest_root " << smallest << std::endl;
  return 0;
}
