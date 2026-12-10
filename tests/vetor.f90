program vetor
  implicit none
  integer :: i, soma
  integer, parameter :: n = 5
  integer :: v(n)

  do i = 1, n
    v(i) = i * i
  end do

  soma = 0
  do i = 1, n
    soma = soma + v(i)
  end do

  write(*,'(A,I6)') 'soma = ', soma
  write(*,'(A,I6)') 'v(3) = ', v(3)
end program vetor
