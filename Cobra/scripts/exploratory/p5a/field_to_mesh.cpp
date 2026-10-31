// P5a integration and meshing stage. One stiffening round: matching and the explicit cycle check, Directional's
// setup_integration, the weighted copy of integrate, the fold count; on a fold-free round, setup_mesher and mesher
// in this same process, on this round's integration state. Spec: INCREMENT_12_P5A_FIELD_TO_MESH.md, steps 2-4.
// Usage: field_to_mesh --match-only mesh.off raw.rawfield outdir
//        field_to_mesh mesh.off raw.rawfield weights.txt lengthRatio outdir
// weights.txt: one weight per mesh edge, in the order of edges.txt (the mesh's EV).
// Exit: 0 ok (fold-free and meshed, or folds found), 11 FIELD_INDEX_ERROR, 12 INTEGRATION_ERROR, 13 MESHER_FAILED.
// `integrated.done` appears in outdir when integration has finished, so the parent can time the mesher apart.
// Directional is MPL-2.0 (github.com/avaxman/Directional, commit 25738730, 2026-07-01).
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numbers>
#include <string>
#include <vector>
#include <Eigen/Core>
#include <Eigen/Sparse>
#include <directional/TriMesh.h>
#include <directional/PCFaceTangentBundle.h>
#include <directional/CartesianField.h>
#include <directional/readOFF.h>
#include <directional/read_raw_field.h>
#include <directional/principal_matching.h>
#include <directional/setup_integration.h>
#include "integrate_weighted.h"
#include <directional/setup_mesher.h>
#include <directional/mesher.h>

static std::ofstream out(const std::string& path) { std::ofstream f(path); f << std::setprecision(17); return f; }

template <class M> static void write_matrix(const std::string& path, const M& m) { auto f = out(path); f << m << "\n"; }

template <class T> static void write_triplets(const std::string& path, const Eigen::SparseMatrix<T>& m) {
  auto f = out(path);
  f << m.rows() << " " << m.cols() << "\n";
  for (int k = 0; k < m.outerSize(); ++k)
    for (typename Eigen::SparseMatrix<T>::InnerIterator it(m, k); it; ++it) f << it.row() << " " << it.col() << " " << it.value() << "\n";
}

// The check effort_to_indices makes with an assertion (gone under NDEBUG). Returns how many interior cycles fail it.
static int check_cycles(const directional::TriMesh& mesh, const directional::CartesianField& field, const std::string& dir) {
  const auto& tb = *field.tb;
  Eigen::VectorXd effortInner(tb.innerAdjacencies.size());
  for (int i = 0; i < tb.innerAdjacencies.size(); i++) effortInner(i) = field.effort(tb.innerAdjacencies(i));
  Eigen::VectorXd d = (tb.cycles * effortInner + (double)field.N * tb.cycleCurvatures).array() / (2.0 * std::numbers::pi);
  std::vector<char> boundary(mesh.V.rows(), 0);
  for (const auto& loop : mesh.boundaryLoops) for (int v : loop) boundary[v] = 1;
  std::vector<char> interior(d.size(), 0);
  for (int v = 0; v < tb.local2Cycle.size(); v++) if (!boundary[v] && tb.local2Cycle(v) >= 0) interior[tb.local2Cycle(v)] = 1;
  int bad = 0;
  auto f = out(dir + "/cycles.txt");     // per cycle: 1 interior / 0 boundary, N x index unrounded, distance to an integer
  for (int i = 0; i < d.size(); i++) {
    const double dist = std::fabs(std::round(d(i)) - d(i));
    f << int(interior[i]) << " " << d(i) << " " << dist << "\n";
    if (interior[i] && !(dist <= 1e-6)) bad++;
  }
  auto s = out(dir + "/singularities.txt");   // local cycle (vertex) and N x index, as Directional stores it
  for (int i = 0; i < field.singLocalCycles.size(); i++) s << field.singLocalCycles(i) << " " << field.singIndices(i) << " " << int(boundary[field.singLocalCycles(i)]) << "\n";
  write_matrix(dir + "/matching.txt", field.matching);
  return bad;
}

int main(int argc, char** argv) {
  const bool matchOnly = argc > 1 && std::strcmp(argv[1], "--match-only") == 0;
  if ((matchOnly && argc < 5) || (!matchOnly && argc < 6)) {
    std::cerr << "usage: field_to_mesh --match-only mesh.off raw.rawfield outdir | field_to_mesh mesh.off raw.rawfield weights.txt lengthRatio outdir\n";
    return 2;
  }
  const char* meshPath = matchOnly ? argv[2] : argv[1];
  const char* rawPath = matchOnly ? argv[3] : argv[2];
  const std::string dir = matchOnly ? argv[4] : argv[5];
  directional::TriMesh mesh, meshCut;
  directional::PCFaceTangentBundle ftb;
  directional::CartesianField raw, combed;
  directional::readOFF(meshPath, mesh);
  ftb.init(mesh);
  int N;
  if (!directional::read_raw_field(rawPath, ftb, N, raw)) { std::cout << "INTEGRATION_ERROR cannot read the field" << std::endl; return 12; }
  directional::principal_matching(raw);
  const int badCycles = check_cycles(mesh, raw, dir);
  if (matchOnly) {
    if (badCycles) { std::cout << "FIELD_INDEX_ERROR " << badCycles << " interior cycles are not whole numbers" << std::endl; return 11; }
    std::cout << "MATCH_OK" << std::endl;
    return 0;
  }
  if (badCycles) { std::cout << "FIELD_INDEX_ERROR " << badCycles << " interior cycles are not whole numbers" << std::endl; return 11; }

  write_matrix(dir + "/edges.txt", mesh.EV);
  write_matrix(dir + "/face_edges.txt", mesh.FE);
  Eigen::VectorXd weights(mesh.EV.rows());
  {  std::ifstream w(argv[3]);
     for (Eigen::Index i = 0; i < weights.size(); i++) if (!(w >> weights(i))) { std::cout << "INTEGRATION_ERROR weights file too short" << std::endl; return 12; } }

  directional::IntegrationData intData(N);
  intData.lengthRatio = std::atof(argv[4]);
  directional::setup_integration(raw, intData, meshCut, combed);
  intData.integralSeamless = true; intData.roundSeams = false;
  Eigen::MatrixXd NFunction, NCorner;
  const bool integrated = directional::integrate_weighted(combed, weights, intData, meshCut, NFunction, NCorner);
  write_matrix(dir + "/cut_faces.txt", meshCut.F);
  write_matrix(dir + "/cut_vertices.txt", meshCut.V);
  write_matrix(dir + "/n_vertex_function.txt", intData.nVertexFunction);
  Eigen::MatrixXd corners(NCorner.rows(), 6);
  for (Eigen::Index f = 0; f < NCorner.rows(); f++) for (int j = 0; j < 3; j++) { corners(f, 2 * j) = NCorner(f, N * j); corners(f, 2 * j + 1) = NCorner(f, N * j + 1); }
  write_matrix(dir + "/corners.txt", corners);
  if (!integrated) { std::cout << "INTEGRATION_ERROR integrate returned false" << std::endl; return 12; }
  if (!corners.allFinite()) { std::cout << "INTEGRATION_ERROR non-finite functions" << std::endl; return 12; }

  // the fold count (the parent recomputes it from corners.txt and refuses any disagreement)
  std::vector<double> A(corners.rows());
  for (Eigen::Index f = 0; f < corners.rows(); f++)
    A[f] = 0.5 * ((corners(f, 2) - corners(f, 0)) * (corners(f, 5) - corners(f, 1)) - (corners(f, 3) - corners(f, 1)) * (corners(f, 4) - corners(f, 0)));
  std::vector<double> absA(A.size());
  std::transform(A.begin(), A.end(), absA.begin(), [](double a) { return std::fabs(a); });
  std::nth_element(absA.begin(), absA.begin() + absA.size() / 2, absA.end());
  double median = absA[absA.size() / 2];
  if (absA.size() % 2 == 0) median = 0.5 * (median + *std::max_element(absA.begin(), absA.begin() + absA.size() / 2));
  int folded = 0, zero = 0;
  for (double a : A) { if (a < 0) folded++; else if (a <= 1e-12 * median) zero++; }
  std::cout << "ROUND triangles " << A.size() << " folded " << folded << " zero_area " << zero << std::endl;
  { auto done = out(dir + "/integrated.tmp"); done << "folded " << folded << " zero_area " << zero << "\n"; }
  std::rename((dir + "/integrated.tmp").c_str(), (dir + "/integrated.done").c_str());   // appears whole, for the parent's clock
  if (folded + zero > 0) return 0;

  directional::MesherData mData;
  directional::setup_mesher(meshCut, intData, mData);
  write_triplets(dir + "/orig2cut.txt", mData.orig2CutMat);
  write_triplets(dir + "/exact_orig2cut.txt", mData.exactOrig2CutMat);
  write_matrix(dir + "/integer_vars.txt", mData.integerVars);
  { auto m = out(dir + "/mesher_input.txt");
    m << "N " << mData.N << "\nvertex_function_size " << mData.vertexNFunction.size()
      << "\nconversion mesher() calls init() with its defaults; exactResolution is unused; USE_GMP_ENABLED converts each double directly to an exact rational\n"; }
  Eigen::MatrixXd V; Eigen::VectorXi D; Eigen::MatrixXi F;
  const bool meshed = directional::mesher(mesh, mData, V, D, F);
  if (!meshed || V.rows() == 0 || D.size() == 0 || !V.allFinite()) { std::cout << "MESHER_FAILED ok=" << meshed << " faces " << D.size() << std::endl; return 13; }
  // The library's vertices repeat from run to run, but the order of its faces and each face's starting corner do
  // not (the same mesh, listed differently). A fixed order: each face from its lowest vertex, the faces sorted.
  std::vector<std::vector<int>> faces(D.size());
  for (Eigen::Index i = 0; i < D.size(); i++) {
    for (int j = 0; j < D(i); j++) faces[i].push_back(F(i, j));
    std::rotate(faces[i].begin(), std::min_element(faces[i].begin(), faces[i].end()), faces[i].end());
  }
  std::sort(faces.begin(), faces.end());
  Eigen::MatrixXi Fixed = Eigen::MatrixXi::Constant(F.rows(), F.cols(), -1);
  for (Eigen::Index i = 0; i < D.size(); i++) {
    D(i) = faces[i].size();
    for (size_t j = 0; j < faces[i].size(); j++) Fixed(i, j) = faces[i][j];
  }
  write_matrix(dir + "/mesh_vertices.txt", V);
  write_matrix(dir + "/mesh_degrees.txt", D);
  write_matrix(dir + "/mesh_faces.txt", Fixed);
  std::cout << "MESHED faces " << D.size() << " vertices " << V.rows() << std::endl;
  return 0;
}
