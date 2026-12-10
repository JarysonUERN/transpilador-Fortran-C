program soma_vetor
  implicit none
  integer :: i, total
  integer :: v(4)

  v(1) = 1
  v(2) = 2
  v(3) = 3
  v(4) = 4

  call soma_array(v, 4, total)
  write(*,'(A,I6)') 'total = ', total
contains
  subroutine soma_array(a, n, s)
    implicit none
    integer :: n, s, i
    integer :: a(n)
    s = 0
    do i = 1, n
      s = s + a(i)
    end do
  end subroutine soma_array
end program soma_vetor
