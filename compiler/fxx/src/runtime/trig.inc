! In paired expressions, prevent an optimizing backend from substituting a
! combined sincos implementation with different last bits on Apple Silicon.
impure elemental real(8) function fpp_cos8(x)
  real(8),intent(in)::x
  real(8),volatile::angle
  angle=x
  fpp_cos8=cos(angle)
end function
impure elemental real(4) function fpp_cos4(x)
  real(4),intent(in)::x
  real(4),volatile::angle
  angle=x
  fpp_cos4=cos(angle)
end function
