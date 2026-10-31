// P5c evaluation driver: one fixed call of libigl's MIQ on a saved triangulation and a saved field.
// Spec: INCREMENT_14_P5C_MIQ_ROOF_ROUTE.md, Part 4. Every setting is fixed there, and only gradientSize comes in.
//
//   miq_driver [--helpers-only] input.off raw.rawfield gradientSize outdir
//
// Exit 0: finished. 20: bad input. 21: a triangle's two field vectors are collinear. Writing is complete-or-absent: each
// file is written under a temporary name and then renamed. MIQ reports no failure of its own (miq.h, ConstrainedSolver.hh),
// so the parent tests what comes out.
//
// This program is built only for evaluation. It compiles in GPL-3.0 CoMISo, so the built program is treated as GPL-3.0 and
// stays in runs/_tools. It is never part of the product or of facade-copilot. See DEPENDENCIES.md.
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <Eigen/Core>
#include <Eigen/Geometry>
#include <igl/readOFF.h>
#include <igl/comb_cross_field.h>
#include <igl/comb_frame_field.h>
#include <igl/compute_frame_field_bisectors.h>
#include <igl/cross_field_mismatch.h>
#include <igl/cut_mesh_from_singularities.h>
#include <igl/find_cross_field_singularities.h>
#include <igl/copyleft/comiso/miq.h>

template <typename M>
static bool write_table(const std::string& path, const M& m, const char* fmt)
{
  const std::string tmp = path + ".part";
  FILE* f = std::fopen(tmp.c_str(), "w");
  if (!f) return false;
  for (Eigen::Index i = 0; i < m.rows(); i++)
    for (Eigen::Index j = 0; j < m.cols(); j++)
      std::fprintf(f, fmt, m(i, j)), std::fputc(j + 1 == m.cols() ? '\n' : ' ', f);
  bool ok = std::fclose(f) == 0;
  return ok && std::rename(tmp.c_str(), path.c_str()) == 0;
}

int main(int argc, char** argv)
{
  const auto t0 = std::chrono::steady_clock::now();
  std::vector<std::string> a(argv + 1, argv + argc);
  const bool helpersOnly = !a.empty() && a[0] == "--helpers-only";
  if (helpersOnly) a.erase(a.begin());
  if (a.size() != 4) { std::cout << "usage: miq_driver [--helpers-only] input.off raw.rawfield gradientSize outdir" << std::endl; return 20; }
  const std::string off = a[0], rawPath = a[1], dir = a[3];
  const double gradientSize = std::stod(a[2]);

  Eigen::MatrixXd V;
  Eigen::MatrixXi F;
  if (!igl::readOFF(off, V, F) || F.rows() == 0 || F.cols() != 3) { std::cout << "cannot read the triangulation" << std::endl; return 20; }

  // The field file: "4 <#F>", then for each triangle the four vectors (u, v, -u, -v). X1 and X2 are the first two, as they are.
  std::ifstream raw(rawPath);
  int N = 0, n = 0;
  if (!(raw >> N >> n) || N != 4 || n != F.rows()) { std::cout << "the field file does not fit the triangulation" << std::endl; return 20; }
  Eigen::MatrixXd X1(n, 3), X2(n, 3);
  for (int f = 0; f < n; f++)
  {
    double v[12];
    for (double& x : v) if (!(raw >> x)) { std::cout << "the field file is too short" << std::endl; return 20; }
    X1.row(f) << v[0], v[1], v[2];
    X2.row(f) << v[3], v[4], v[5];
    const double s = Eigen::Vector3d(v[0], v[1], v[2]).cross(Eigen::Vector3d(v[3], v[4], v[5])).norm();
    if (!(s > 1e-12)) { std::cout << "triangle " << f << " has collinear field vectors" << std::endl; return 21; }
  }

  // The same steps, in the same order, as miq's own convenience overload (miq.cpp:1501-1516), so their arrays can be saved.
  Eigen::MatrixXd BIS1, BIS2, BIS1c, BIS2c, PD1c, PD2c;
  igl::compute_frame_field_bisectors(V, F, X1, X2, BIS1, BIS2);
  igl::comb_cross_field(V, F, BIS1, BIS2, BIS1c, BIS2c);
  Eigen::Matrix<int, Eigen::Dynamic, 3> MMatch, Seams;
  igl::cross_field_mismatch(V, F, BIS1c, BIS2c, true, MMatch);
  Eigen::Matrix<int, Eigen::Dynamic, 1> singular, index;
  igl::find_cross_field_singularities(V, F, MMatch, singular, index);
  igl::cut_mesh_from_singularities(V, F, MMatch, Seams);
  igl::comb_frame_field(V, F, X1, X2, BIS1c, BIS2c, PD1c, PD2c);

  Eigen::MatrixXi sing(singular.rows(), 2);
  sing.col(0) = singular;
  sing.col(1) = index;
  bool ok = write_table(dir + "/mmatch.txt", MMatch, "%d") && write_table(dir + "/singular.txt", sing, "%d")
    && write_table(dir + "/seams.txt", Seams, "%d") && write_table(dir + "/pd1c.txt", PD1c, "%.17g") && write_table(dir + "/pd2c.txt", PD2c, "%.17g");
  if (!ok) { std::cout << "cannot write the helper arrays" << std::endl; return 20; }

  if (!helpersOnly)
  {
    Eigen::MatrixXd UV;
    Eigen::MatrixXi FUV;
    igl::copyleft::comiso::miq(V, F, PD1c, PD2c, MMatch, singular, Seams, UV, FUV,
      gradientSize, /*stiffness*/ 5.0, /*directRound*/ false, /*iter*/ 5u, /*localIter*/ 5u,
      /*doRound*/ true, /*singularityRound*/ true, std::vector<int>(), std::vector<std::vector<int>>());
    if (!write_table(dir + "/uv.txt", UV, "%.17g") || !write_table(dir + "/fuv.txt", FUV, "%d")) { std::cout << "cannot write the map" << std::endl; return 20; }
  }
  std::cout << "driver_seconds " << std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() << std::endl;
  return 0;
}
