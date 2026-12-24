# Reading the size of a texture in the picture

With `texel_check: true`, look in `views/<shot>.json` under `texels.by_package`. This is advice for the
assembled set at the middle frame. It cannot tell what changes after the set views, or what is sharp
through focus, motion blur or the finished lens.

Each row names a material and one picture feeding its active surface, preferring the kit's colour map.
`scale` describes the library record when `assets` is true. For surfaces the image path must match a unique library
entry. Packed model images use the containing model’s dimensions. Only a source width or model dimensions count
as measured. `extent_m` gives both sides where available. A default metre, an estimate, a size of unknown
origin or the pixel aspect alone does not give the physical size. `declared_patch_m` gives the kit's
initial tile size for box or flat object projection. The check flags a difference of a factor of two
or more on either known axis. In particular a 1 × 2 m source used at 1 × 1 m gets a finding. Use
`assets.shaped` to keep the source proportions when appropriate. UVs have their own scale.

`texels_per_pixel` gives the least and greatest density across screen directions, each the median over
that material in this package. The check reads the change of the actual image coordinates across one
pixel, including changes made to the mapping after the material was built. One texel per pixel is 1:1.
A factor of two is one mip level. At half a texel per pixel or less, inspect for softness or blocks
(`magnified`). Two or more means the view shrinks the source (`minified`), often expected with distance
or at a grazing angle. Check an intentional tile size against a known dimension before changing it.

The extra render uses the ID pass's single sample and visibility settings. It runs only if a supported
image material is present. `pixels` counts its pixels and `cells` counts disjoint 2 × 2 squares wholly
within one package, material and projection. Narrow edges may have no cells. A median can miss a small
bad patch. The pass measures flat and box projections of still images on the outer node tree. It uses
the dominant face at a blended box seam and ignores holes made by alpha, true displacement, pictures
inside shader groups and secondary maps. Read `unsupported` and any `not observed` reason alongside the
numbers. No finding decides a vote.
